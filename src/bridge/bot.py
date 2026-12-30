"""Discord bot: thread per conversation, allowlisted channels only."""
import asyncio
import time

import discord
from .config import Config
from .limits import LimitTracker, question_weight, tier_of
from .filter import attachments_ok, is_blocked, looks_like_spam
from .queue_manager import QuestionQueue
from .report import daily_report
from .adapter import StubAdapter

ADAPTER_TIMEOUT = 180  # a hung adapter must not block the queue forever
MAX_REPLY_CHARS = 20000
MAX_QUEUED_PER_USER = 3
NOTICE_EVERY = 60  # seconds between bot notices to the same user

class BridgeBot(discord.Client):
    def __init__(self, config: Config, adapter=None):
        intents = discord.Intents.default()
        intents.message_content = True
        super().__init__(intents=intents)
        self.config = config
        self.adapter = adapter or StubAdapter()
        self.limits = LimitTracker(config.cooldown_seconds, config.daily_limits,
                                   config.owner_id, config.global_daily_limit,
                                   config.limits_file)
        self.questions = QuestionQueue()
        self.notices = {}       # user_id -> last notice time, stops reply floods
        self.thread_owners = {}  # thread_id -> user_id who started it

    async def setup_hook(self):
        self.worker_task = self.loop.create_task(
            self.questions.worker(self.handle_job, self.drop_job))

    async def _send(self, channel, text):
        # Replies must never ping @everyone, roles or users.
        await channel.send(text, allowed_mentions=discord.AllowedMentions.none())

    async def _notice(self, channel, user_id, text):
        now = time.time()
        if now - self.notices.get(user_id, 0) < NOTICE_EVERY:
            return
        if len(self.notices) > 1000:
            self.notices = {u: t for u, t in self.notices.items() if now - t < NOTICE_EVERY}
        self.notices[user_id] = now
        try:
            await self._send(channel, text)
        except discord.HTTPException:
            pass

    async def handle_job(self, job):
        message, thread, weight = job if len(job) == 3 else (*job, 1)
        attachments = [a.url for a in message.attachments]
        text = message.content.strip() or "(attachment only, no text)"
        try:
            reply = await asyncio.wait_for(
                self.adapter.ask(text, attachments, message.author.id, thread.id),
                timeout=ADAPTER_TIMEOUT)
        except Exception:
            reply = "Sorry, something went wrong answering that. Please try again."
        if isinstance(reply, bytes):
            reply = reply.decode("utf-8", "replace")
        reply = str(reply or "").strip() or "Sorry, I got an empty reply. Please try again."
        if len(reply) > MAX_REPLY_CHARS:
            reply = reply[:MAX_REPLY_CHARS] + "\n[reply cut, it was too long]"
        try:
            if getattr(thread, "archived", False):
                await thread.edit(archived=False)
            for i in range(0, len(reply), 1900):  # Discord caps messages at 2000 chars
                await self._send(thread, reply[i:i + 1900])
        except discord.HTTPException:
            pass  # thread deleted or no permission: nothing more we can do

    async def drop_job(self, job):
        """Job dropped by the kill switch: refund and tell the user."""
        message, thread, weight = job if len(job) == 3 else (*job, 1)
        self.limits.refund(message.author.id, weight)
        try:
            await self._send(thread, "Bridge was stopped before this was answered. "
                                     "It does not count against your limit.")
        except discord.HTTPException:
            pass

    async def on_message(self, message):
        if message.author.bot:
            return
        parent_id = getattr(message.channel, "parent_id", None)
        if message.channel.id not in self.config.allowed_channels \
                and parent_id not in self.config.allowed_channels:
            return
        text = message.content.strip()
        if not text and not message.attachments:
            return
        command = " ".join(text.lower().split())
        if command.startswith("!bridge") and message.author.id != self.config.owner_id:
            return
        if command == "!bridge kill":
            for job in self.questions.kill():
                await self.drop_job(job)
            await self._send(message.channel,
                             "Bridge stopped. Owner can revive with !bridge revive")
            return
        if command == "!bridge revive":
            self.questions.revive()
            await self._send(message.channel, "Bridge running again.")
            return
        if command == "!bridge report":
            try:  # usage IDs are private: DM the owner, never post in a thread
                await message.author.send(daily_report(self.limits.usage()))
            except discord.HTTPException:
                await self._send(message.channel, "Could not DM you the report.")
            return
        if command.startswith("!bridge"):
            return  # unknown owner command, not a question
        if not self.questions.enabled:
            await self._notice(message.channel, message.author.id,
                               "Bridge is stopped right now.")
            return
        if is_blocked(text, self.config.blocked_words) or looks_like_spam(text):
            await self._notice(message.channel, message.author.id,
                               "That message was blocked by the filter.")
            return
        ok, reason = attachments_ok(message.attachments)
        if not ok:
            await self._notice(message.channel, message.author.id,
                               f"Attachment refused: {reason}.")
            return
        in_thread = isinstance(message.channel, discord.Thread)
        if in_thread:
            starter = self.thread_owners.get(message.channel.id)
            if starter is not None and starter != message.author.id \
                    and message.author.id != self.config.owner_id:
                await self._notice(message.channel, message.author.id,
                                   "This thread belongs to another member. "
                                   "Ask in the main channel to get your own thread.")
                return
        weight = question_weight(text, len(message.attachments))
        allowed, reason = self.limits.check(message.author.id,
                                            tier_of(message.author, self.config), weight)
        if not allowed:
            await self._notice(message.channel, message.author.id, f"Please wait: {reason}")
            return
        self.limits.record(message.author.id, weight)
        try:
            if in_thread:
                thread = message.channel
            else:
                thread = await message.create_thread(
                    name=f"Question by {message.author.display_name}"[:90])
        except discord.HTTPException:
            self.limits.refund(message.author.id, weight)
            await self._notice(message.channel, message.author.id,
                               "Could not open a thread for that. Please try again.")
            return
        if len(self.thread_owners) > 1000:
            self.thread_owners.pop(next(iter(self.thread_owners)))
        self.thread_owners.setdefault(thread.id, message.author.id)
        key = None if message.author.id == self.config.owner_id else message.author.id
        if not await self.questions.submit((message, thread, weight), key, MAX_QUEUED_PER_USER):
            self.limits.refund(message.author.id, weight)
            await self._notice(thread, message.author.id,
                               "Queue is full, stopped, or you already have "
                               f"{MAX_QUEUED_PER_USER} questions waiting. "
                               "It does not count against your limit.")

def run():
    config = Config.from_env()
    if not config.owner_id or not config.allowed_channels:
        raise SystemExit("Set OWNER_ID and ALLOWED_CHANNELS in environment first.")
    if not config.token:
        raise SystemExit("Set DISCORD_BOT_TOKEN in environment first. Never put it in code.")
    BridgeBot(config).run(config.token)

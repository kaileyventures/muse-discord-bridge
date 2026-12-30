"""Discord bot: thread per conversation, allowlisted channels only."""
import asyncio
import json
import logging
import os
import tempfile
import time

import discord
from .config import Config
from .limits import LimitTracker, question_weight, tier_of
from .filter import attachments_ok, clean_name, is_blocked, looks_like_spam
from .queue_manager import QuestionQueue
from .report import daily_report
from .adapter import StubAdapter

log = logging.getLogger("bridge")  # audit #15: ids and actions, never text/token
ADAPTER_TIMEOUT = 60  # audit #12: a hung adapter must not block the queue long
MAX_REPLY_CHARS = 20000
MAX_QUEUED_PER_USER = 3
MAX_QUEUED_OWNER = 10  # audit #21
NOTICE_EVERY = 60  # seconds between bot notices to the same user

class BridgeBot(discord.Client):
    def __init__(self, config: Config, adapter=None):
        intents = discord.Intents.default()
        intents.message_content = True
        # Audit #24: role tiers need the members intent (enable Server
        # Members Intent in the Developer Portal too, see SETUP.md).
        intents.members = bool(config.mod_role_ids or config.new_role_ids)
        super().__init__(intents=intents)
        self.config = config
        self.adapter = adapter or StubAdapter()
        self.limits = LimitTracker(config.cooldown_seconds, config.daily_limits,
                                   config.owner_id, config.global_daily_limit,
                                   config.limits_file)
        self.questions = QuestionQueue()
        self.notices = {}       # user_id -> last notice time, stops reply floods
        self.thread_owners = self._load_thread_owners()  # thread_id -> user_id

    # Thread owners persist beside the limits file (audit #3); unknown
    # threads are refused, so a restart cannot enable hijack either way.
    def _owners_path(self):
        return f"{self.config.limits_file}.threads.json" if self.config.limits_file else ""

    def _load_thread_owners(self):
        path = self._owners_path()
        if not path:
            return {}
        try:
            with open(path) as handle:
                return {int(k): int(v) for k, v in json.load(handle).items()}
        except FileNotFoundError:
            return {}
        except Exception:
            log.warning("thread owners file unreadable, starting fresh")
            return {}

    def _save_thread_owners(self):
        path = self._owners_path()
        if not path:
            return
        try:
            fd, tmp = tempfile.mkstemp(
                dir=os.path.dirname(os.path.abspath(path)), suffix=".tmp")
            try:
                os.fchmod(fd, 0o600)
                with os.fdopen(fd, "w") as handle:
                    json.dump(self.thread_owners, handle)
                os.replace(tmp, path)
            except BaseException:
                try:
                    os.unlink(tmp)
                except OSError:
                    pass
                raise
        except OSError:
            log.warning("could not save thread owners file")

    async def setup_hook(self):
        self.worker_task = self.loop.create_task(
            self.questions.worker(self.handle_job, self.drop_job))

    async def _send(self, channel, text):
        # Replies must never ping @everyone, roles or users, and never
        # auto-embed links (audit #10: phishing preview/tracking).
        await channel.send(text, allowed_mentions=discord.AllowedMentions.none(),
                           suppress_embeds=True)

    async def _notice(self, author, text):
        """DM the notice (audit #22): limit/filter state is not public.
        Members with DMs closed simply get no notice."""
        user_id = author.id
        now = time.time()
        if now - self.notices.get(user_id, 0) < NOTICE_EVERY:
            return
        if len(self.notices) > 1000:
            self.notices = {u: t for u, t in self.notices.items() if now - t < NOTICE_EVERY}
        self.notices[user_id] = now
        try:
            await self._send(author, text)
        except discord.HTTPException:
            pass

    async def handle_job(self, job):
        # Job is a snapshot taken at submit time (audit #4): later edits
        # or deletion of the message cannot change what was checked.
        user_id, thread, weight, text, attachments, is_owner = job
        failed = False
        try:
            reply = await asyncio.wait_for(
                self.adapter.ask(text, attachments, user_id, thread.id,
                                 is_owner=is_owner),
                timeout=ADAPTER_TIMEOUT)
        except Exception:
            failed = True
            log.exception("adapter failed for user %s", user_id)
            reply = "Sorry, something went wrong answering that. Please try again."
        if isinstance(reply, bytes):
            reply = reply.decode("utf-8", "replace")
        reply = str(reply or "").strip()
        if not reply:
            failed = True
            reply = "Sorry, I got an empty reply. Please try again."
        if failed:
            self.limits.refund(user_id, weight)  # audit #8
        if len(reply) > MAX_REPLY_CHARS:
            reply = reply[:MAX_REPLY_CHARS] + "\n[reply cut, it was too long]"
        if not self.questions.enabled:
            # Audit #7: killed while answering, post nothing, refund.
            if not failed:
                self.limits.refund(user_id, weight)
            log.info("reply dropped after kill for user %s", user_id)
            return
        try:
            if getattr(thread, "archived", False):
                await thread.edit(archived=False)
            for i in range(0, len(reply), 1900):  # Discord caps messages at 2000 chars
                await self._send(thread, reply[i:i + 1900])
        except discord.HTTPException:
            log.warning("could not post reply in thread %s", thread.id)

    async def drop_job(self, job):
        """Job dropped by the kill switch: refund and tell the user."""
        user_id, thread, weight = job[0], job[1], job[2]
        self.limits.refund(user_id, weight)
        log.info("queued job dropped for user %s", user_id)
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
        is_owner = message.author.id == self.config.owner_id
        command = " ".join(text.lower().split())
        if command.startswith("!bridge") and not is_owner:
            return
        if command == "!bridge kill":
            log.info("bridge killed by owner")
            for job in self.questions.kill():
                await self.drop_job(job)
            await self._send(message.channel,
                             "Bridge stopped. Owner can revive with !bridge revive")
            return
        if command == "!bridge revive":
            log.info("bridge revived by owner")
            self.questions.revive()
            await self._send(message.channel, "Bridge running again.")
            return
        if command == "!bridge report":
            try:  # usage IDs are private: DM the owner, never post in a thread
                await message.author.send(daily_report(self.limits.usage()),
                                          suppress_embeds=True)
            except discord.HTTPException:
                await self._send(message.channel, "Could not DM you the report.")
            return
        if command.startswith("!bridge"):
            return  # unknown owner command, not a question
        if not self.questions.enabled:
            await self._notice(message.author, "Bridge is stopped right now.")
            return
        filenames = " ".join(getattr(a, "filename", "") or ""
                             for a in message.attachments)
        if is_blocked(text, self.config.blocked_words) \
                or is_blocked(filenames, self.config.blocked_words) \
                or looks_like_spam(text):
            log.info("message blocked for user %s", message.author.id)
            await self._notice(message.author,
                               "That message was blocked by the filter.")
            return
        ok, reason = attachments_ok(message.attachments)
        if not ok:
            await self._notice(message.author, f"Attachment refused: {reason}.")
            return
        in_thread = isinstance(message.channel, discord.Thread)
        if in_thread and not is_owner:
            # Audit #3: only the member who started a bot thread may ask
            # in it. Unknown thread (restart, manual thread) = refuse.
            if self.thread_owners.get(message.channel.id) != message.author.id:
                log.info("thread follow-up refused for user %s", message.author.id)
                await self._notice(message.author,
                                   "That thread is not yours, or the bridge "
                                   "restarted. Ask in the main channel to "
                                   "get your own thread.")
                return
        weight = question_weight(text, len(message.attachments))
        allowed, reason = self.limits.check(message.author.id,
                                            tier_of(message.author, self.config), weight)
        if not allowed:
            await self._notice(message.author, f"Please wait: {reason}")
            return
        cap = MAX_QUEUED_OWNER if is_owner else MAX_QUEUED_PER_USER
        if not self.questions.can_accept(message.author.id, cap):
            # Audit #2: refuse before recording or creating any thread.
            await self._notice(message.author,
                               "Queue is full, or you already have "
                               f"{cap} questions waiting. "
                               "It does not count against your limit.")
            return
        self.limits.record(message.author.id, weight)
        name = clean_name(message.author.display_name)
        if is_blocked(name, self.config.blocked_words):
            name = "member"
        try:
            if in_thread:
                thread = message.channel
            elif self.config.private_threads:
                # Audit #5: private thread, only starter + bot + mods see it.
                thread = await message.channel.create_thread(
                    name=f"Question by {name}"[:90], message=message,
                    type=discord.ChannelType.private_thread, invitable=False)
            else:
                thread = await message.create_thread(
                    name=f"Question by {name}"[:90])
        except discord.HTTPException:
            self.limits.refund(message.author.id, weight)
            await self._notice(message.author,
                               "Could not open a thread for that. Please try again.")
            return
        if thread.id not in self.thread_owners:
            if len(self.thread_owners) > 1000:
                self.thread_owners.pop(next(iter(self.thread_owners)))
            self.thread_owners[thread.id] = message.author.id
            self._save_thread_owners()
        job = (message.author.id, thread, weight,
               text or "(attachment only, no text)",
               [a.url for a in message.attachments], is_owner)
        if not await self.questions.submit(job, message.author.id, cap):
            self.limits.refund(message.author.id, weight)
            if not in_thread:
                try:
                    await thread.delete()  # no empty-thread spam (audit #2)
                except discord.HTTPException:
                    pass
            await self._notice(message.author,
                               "Queue is full, stopped, or you already have "
                               f"{cap} questions waiting. "
                               "It does not count against your limit.")

def run():
    logging.basicConfig(level=logging.INFO,
                        format="%(asctime)s %(name)s %(levelname)s %(message)s")
    config = Config.from_env()
    if not config.owner_id or not config.allowed_channels:
        raise SystemExit("Set OWNER_ID and ALLOWED_CHANNELS in environment first.")
    if not config.token:
        raise SystemExit("Set DISCORD_BOT_TOKEN in environment first. Never put it in code.")
    BridgeBot(config).run(config.token)

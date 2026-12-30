"""Discord bot: thread per conversation, allowlisted channels only."""
import asyncio
import json
import logging
import os
import re
import tempfile
import time

import discord
from .config import Config
from .limits import LimitTracker, question_weight, tier_of
from .filter import attachments_ok, clean_name, is_blocked, looks_like_spam
from .queue_manager import QuestionQueue
from .report import daily_report, weekly_report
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
        self.inflight = {}      # user_id -> thread creations in progress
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
                return {int(k): int(v) for k, v in
                        list(json.load(handle).items())[:1000]
                        if int(k) > 0 and int(v) > 0}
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
        if len(self.notices) >= 1000 and user_id not in self.notices:
            self.notices = {u: t for u, t in self.notices.items() if now - t < NOTICE_EVERY}
            if len(self.notices) >= 1000:
                return  # flood of distinct users: skip notice, stay bounded
        self.notices[user_id] = now
        try:
            await self._send(author, text)
        except Exception:
            pass  # closed DMs etc: a notice must never crash the handler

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
        except Exception as error:
            failed = True
            log.warning("adapter failed for user %s: %s",
                        user_id, type(error).__name__)  # never log its text
            reply = "Sorry, something went wrong answering that. Please try again."
        if isinstance(reply, bytes):
            reply = reply[:MAX_REPLY_CHARS].decode("utf-8", "replace")
        if not isinstance(reply, str):
            failed = True  # non-text reply: do not leak its repr to Discord
            reply = ""
        reply = reply.strip()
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
        if getattr(thread, "archived", False):
            try:
                await thread.edit(archived=False)
            except discord.HTTPException:
                pass  # sending may still unarchive it; try anyway
        sent_parts = 0
        try:
            for i in range(0, len(reply), 1900):  # Discord caps messages at 2000 chars
                if sent_parts and not self.questions.enabled:
                    log.info("reply stopped mid-send after kill for user %s", user_id)
                    return  # part already delivered: no refund, post no more
                await self._send(thread, reply[i:i + 1900])
                sent_parts += 1
        except discord.HTTPException:
            log.warning("could not post reply in thread %s", thread.id)
            if not failed:
                self.limits.refund(user_id, weight)  # answer never arrived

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

    async def _dm_owner(self, message, text):
        """Usage reports are private: DM the owner, never post in a thread."""
        try:
            await message.author.send(text, suppress_embeds=True,
                                      allowed_mentions=discord.AllowedMentions.none())
        except discord.HTTPException:
            try:
                await self._send(message.channel, "Could not DM you the report.")
            except discord.HTTPException:
                pass

    async def _limit_command(self, message, command):
        """Owner only (checked by caller): !bridge limit @user N sets that
        user's daily limit, !bridge limit @user reset removes it."""
        usage = "Usage: !bridge limit @user <number> or !bridge limit @user reset"
        mentions = re.findall(r"<@!?(\d{1,20})>", command)
        parts = command.split()
        # Accept reset before or after the mention; anything else is usage.
        # Exactly one mention: two mentions must not silently pick the first,
        # and a giant fake ID must not crash int conversion.
        rest = [p for p in parts[2:] if not re.fullmatch(r"<@!?\d+>", p)]
        if len(mentions) != 1 or len(rest) != 1:
            reply = usage
        else:
            user_id = int(mentions[0])
            if rest[0] == "reset":
                existed = self.limits.clear_override(user_id)
                log.info("limit override reset for user %s", user_id)
                reply = (f"Daily limit override removed for user {user_id}."
                         if existed else
                         f"User {user_id} had no daily limit override.")
            else:
                try:
                    if len(rest[0]) > 6:
                        raise ValueError
                    limit = int(rest[0])
                    self.limits.set_override(user_id, limit)
                except ValueError:
                    reply = usage
                else:
                    log.info("limit override set for user %s to %s",
                             user_id, limit)
                    reply = f"Daily limit for user {user_id} set to {limit}."
        await self._dm_owner(message, reply)  # a member's limit is private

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
        is_command = command == "!bridge" or command.startswith("!bridge ")
        if is_command and not is_owner:
            return
        if command == "!bridge kill":
            log.info("bridge killed by owner")
            for job in self.questions.kill():
                await self.drop_job(job)
            try:
                await self._send(message.channel,
                                 "Bridge stopped. Owner can revive with !bridge revive")
            except discord.HTTPException:
                pass
            return
        if command == "!bridge revive":
            log.info("bridge revived by owner")
            self.questions.revive()
            try:
                await self._send(message.channel, "Bridge running again.")
            except discord.HTTPException:
                pass
            return
        if command == "!bridge report":
            await self._dm_owner(message, daily_report(self.limits.usage()))
            return
        if command == "!bridge weekly":
            await self._dm_owner(message, weekly_report(self.limits.weekly()))
            return
        if command == "!bridge limit" or command.startswith("!bridge limit "):
            await self._limit_command(message, command)
            return
        if is_command:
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
        # Reserve a slot before any await: concurrent messages from one
        # user must not all pass the cap check, then race to create
        # threads (final audit race).
        waiting = (self.questions.per_key.get(message.author.id, 0)
                   + self.inflight.get(message.author.id, 0))
        total_waiting = self.questions.queue.qsize() + sum(self.inflight.values())
        if not self.questions.can_accept(message.author.id, cap) or waiting >= cap \
                or total_waiting >= self.questions.queue.maxsize:
            await self._notice(message.author,
                               "Queue is full, or you already have "
                               f"{cap} questions waiting. "
                               "It does not count against your limit.")
            return
        self.inflight[message.author.id] = self.inflight.get(message.author.id, 0) + 1
        thread = None
        try:
            self.limits.record(message.author.id, weight)
            name = clean_name(message.author.display_name)
            if is_blocked(name, self.config.blocked_words):
                name = "member"
            if in_thread:
                thread = message.channel
            elif self.config.private_threads:
                # No message= here: discord.py ignores type when a message
                # is passed and always makes a PUBLIC thread (final audit).
                thread = await message.channel.create_thread(
                    name=f"Question by {name}"[:90],
                    type=discord.ChannelType.private_thread, invitable=True)
                await thread.add_user(message.author)
            else:
                thread = await message.create_thread(
                    name=f"Question by {name}"[:90])
            if not in_thread:
                # Only bot-created threads get an owner record; the owner
                # asking in an unknown thread must not claim it.
                if len(self.thread_owners) >= 1000:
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
                        await thread.delete()  # no empty-thread spam
                    except discord.HTTPException:
                        pass
                await self._notice(message.author,
                                   "Queue is full, stopped, or you already have "
                                   f"{cap} questions waiting. "
                                   "It does not count against your limit.")
        except Exception as error:
            # Any failure after recording: refund, clean up, tell the user.
            log.warning("question setup failed for user %s: %s",
                        message.author.id, type(error).__name__)
            self.limits.refund(message.author.id, weight)
            if thread is not None and not in_thread:
                try:
                    await thread.delete()
                except Exception:
                    pass
            await self._notice(message.author,
                               "Could not open a thread for that. Please try again.")
        finally:
            left = self.inflight.get(message.author.id, 1) - 1
            if left > 0:
                self.inflight[message.author.id] = left
            else:
                self.inflight.pop(message.author.id, None)

def run():
    logging.basicConfig(level=logging.INFO,
                        format="%(asctime)s %(name)s %(levelname)s %(message)s")
    config = Config.from_env()
    if not config.owner_id or not config.allowed_channels:
        raise SystemExit("Set OWNER_ID and ALLOWED_CHANNELS in environment first.")
    if not config.token:
        raise SystemExit("Set DISCORD_BOT_TOKEN in environment first. Never put it in code.")
    BridgeBot(config).run(config.token)

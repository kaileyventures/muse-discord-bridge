"""Discord bot: thread per conversation, allowlisted channels only."""
import discord
from .config import Config
from .limits import LimitTracker, question_weight
from .filter import is_blocked, looks_like_spam
from .queue_manager import QuestionQueue
from .report import daily_report
from .adapter import StubAdapter

def tier_of(member) -> str:
    names = {role.name.lower() for role in getattr(member, "roles", [])}
    if names & {"mod", "moderator", "admin"}:
        return "mod"
    if names & {"new", "new member"}:
        return "new"
    return "regular"

class BridgeBot(discord.Client):
    def __init__(self, config: Config, adapter=None):
        intents = discord.Intents.default()
        intents.message_content = True
        super().__init__(intents=intents)
        self.config = config
        self.adapter = adapter or StubAdapter()
        self.limits = LimitTracker(config.cooldown_seconds, config.daily_limits, config.owner_id)
        self.questions = QuestionQueue()

    async def setup_hook(self):
        self.worker_task = self.loop.create_task(self.questions.worker(self.handle_job))

    async def handle_job(self, job):
        message, thread = job
        attachments = [a.url for a in message.attachments]
        try:
            reply = await self.adapter.ask(message.content, attachments, message.author.id, thread.id)
        except Exception:
            reply = "Sorry, something went wrong answering that. Please try again."
        reply = (reply or "").strip() or "Sorry, I got an empty reply. Please try again."
        for i in range(0, len(reply), 1900):  # Discord caps messages at 2000 chars
            await thread.send(reply[i:i + 1900])

    async def on_message(self, message):
        if message.author.bot:
            return
        channel_id = getattr(message.channel, "parent_id", None) or message.channel.id
        if channel_id not in self.config.allowed_channels:
            return
        text = message.content.strip()
        if not text and not message.attachments:
            return
        command = text.lower()
        if command.startswith("!bridge") and message.author.id != self.config.owner_id:
            return
        if command == "!bridge kill":
            self.questions.kill()
            await message.channel.send("Bridge stopped. Owner can revive with !bridge revive")
            return
        if command == "!bridge revive":
            self.questions.revive()
            await message.channel.send("Bridge running again.")
            return
        if command == "!bridge report":
            await message.channel.send(daily_report(self.limits.usage()))
            return
        if command.startswith("!bridge"):
            return  # unknown owner command, not a question
        if not self.questions.enabled:
            await message.channel.send("Bridge is stopped right now.")
            return
        if is_blocked(text, self.config.blocked_words) or looks_like_spam(text):
            await message.channel.send("That message was blocked by the filter.")
            return
        weight = question_weight(text, bool(message.attachments))
        allowed, reason = self.limits.check(message.author.id, tier_of(message.author), weight)
        if not allowed:
            await message.channel.send(f"Please wait: {reason}")
            return
        self.limits.record(message.author.id, weight)
        try:
            if isinstance(message.channel, discord.Thread):
                thread = message.channel
            else:
                thread = await message.create_thread(name=f"Question by {message.author.display_name}"[:90])
        except discord.HTTPException:
            self.limits.refund(message.author.id, weight)
            await message.channel.send("Could not open a thread for that. Please try again.")
            return
        if not await self.questions.submit((message, thread)):
            self.limits.refund(message.author.id, weight)
            await thread.send("Queue is full right now. Please try again in a bit.")

def run():
    config = Config.from_env()
    if not config.owner_id or not config.allowed_channels:
        raise SystemExit("Set OWNER_ID and ALLOWED_CHANNELS in environment first.")
    if not config.token:
        raise SystemExit("Set DISCORD_BOT_TOKEN in environment first. Never put it in code.")
    BridgeBot(config).run(config.token)

import asyncio, logging, os, stat, sys, tempfile, types
sys.path.insert(0, "src")

# Minimal fake discord so bot.py runtime paths are tested anywhere (#18).
fake = types.ModuleType("discord")
class HTTPException(Exception):
    pass
class Intents:
    def __init__(self):
        self.message_content = False
        self.members = False
    @classmethod
    def default(cls):
        return cls()
class AllowedMentions:
    @staticmethod
    def none():
        return "none"
class Client:
    def __init__(self, intents=None):
        self.intents = intents
class Thread:
    pass
class ChannelType:
    private_thread = "private"
    public_thread = "public"
fake.HTTPException, fake.Intents = HTTPException, Intents
fake.AllowedMentions, fake.Client = AllowedMentions, Client
fake.Thread, fake.ChannelType = Thread, ChannelType
sys.modules["discord"] = fake

from bridge.bot import BridgeBot
from bridge.config import Config
from bridge.filter import attachments_ok, clean_name, is_blocked, looks_like_spam
from bridge.limits import LimitTracker, tier_of
from bridge.queue_manager import QuestionQueue

class Author:
    def __init__(self, uid, name="Member", roles=None):
        self.id, self.display_name, self.bot = uid, name, False
        self.roles = roles or []
        self.sent = []
    async def send(self, text, **kwargs):
        self.sent.append((text, kwargs))

class Channel:
    next_id = 100
    def __init__(self, cid=10, parent_id=None):
        self.id, self.parent_id, self.sent = cid, parent_id, []
        self.threads = []
    async def send(self, text, **kwargs):
        self.sent.append((text, kwargs))
    async def create_thread(self, name=None, message=None, type=None, invitable=True):
        thread = FakeThread(Channel.next_id, parent_id=self.id)
        Channel.next_id += 1
        thread.name, thread.type = name, type
        self.threads.append(thread)
        return thread

class FakeThread(Channel, Thread):
    def __init__(self, cid, parent_id=10):
        super().__init__(cid, parent_id)
        self.archived, self.deleted, self.name, self.type = False, False, "", None
    async def delete(self):
        self.deleted = True
    async def add_user(self, user):
        self.added = getattr(self, "added", []) + [user.id]
    async def edit(self, archived=False):
        self.archived = archived

class Message:
    def __init__(self, author, channel, content, attachments=None):
        self.author, self.channel = author, channel
        self.content, self.attachments = content, attachments or []
    async def create_thread(self, name=None):
        return await self.channel.create_thread(name=name, message=self)

class Adapter:
    def __init__(self, reply="answer", fail=False, on_ask=None):
        self.reply, self.fail, self.on_ask, self.calls = reply, fail, on_ask, []
    async def ask(self, text, attachments=None, user_id=0, thread_id=0, is_owner=False):
        self.calls.append((text, attachments, user_id, is_owner))
        if self.on_ask:
            self.on_ask()
        if self.fail:
            raise RuntimeError("boom")
        return self.reply

def make_bot(adapter=None, **kw):
    config = Config(owner_id=1, allowed_channels={10}, cooldown_seconds=0, **kw)
    return BridgeBot(config, adapter or Adapter())

def queued_job(bot):
    job, key = bot.questions.queue.get_nowait()
    bot.questions.queue.task_done()
    return job

def test_snapshot_is_owner_and_suppress_embeds():
    async def run():
        adapter = Adapter()
        bot = make_bot(adapter)
        channel, author = Channel(), Author(2)
        message = Message(author, channel, "original question")
        await bot.on_message(message)
        message.content = "edited badword text"  # edit after check (#4)
        await bot.handle_job(queued_job(bot))
        assert adapter.calls[0][0] == "original question"
        assert adapter.calls[0][3] is False  # member flag (#1)
        thread = channel.threads[0]
        assert thread.sent[0][1]["suppress_embeds"] is True  # #10
        assert thread.sent[0][1]["allowed_mentions"] == "none"
    asyncio.run(run())

def test_queue_full_creates_no_thread_and_no_charge():
    async def run():
        bot = make_bot()
        bot.questions = QuestionQueue(maxsize=1)
        await bot.questions.submit("dummy")
        channel, author = Channel(), Author(2)
        await bot.on_message(Message(author, channel, "hello"))
        assert channel.threads == []  # #2
        assert bot.limits.usage() == {}
        assert author.sent and "Queue is full" in author.sent[0][0]
        assert channel.sent == []  # notice is DM only (#22)
    asyncio.run(run())

def test_unknown_thread_refused_known_thread_ok():
    async def run():
        bot = make_bot()
        thread, author = FakeThread(55), Author(2)
        await bot.on_message(Message(author, thread, "follow up"))
        assert bot.questions.queue.empty()  # #3 hijack/restart
        bot.thread_owners[55] = 2
        await bot.on_message(Message(author, thread, "follow up"))
        assert not bot.questions.queue.empty()
    asyncio.run(run())

def test_kill_during_answer_posts_nothing_and_refunds():
    async def run():
        bot = make_bot()
        bot.adapter = Adapter(on_ask=lambda: bot.questions.kill())
        channel, author = Channel(), Author(2)
        await bot.on_message(Message(author, channel, "hello"))
        assert bot.limits.usage() == {2: 1}
        await bot.handle_job(queued_job(bot))
        assert channel.threads[0].sent == []  # #7
        assert bot.limits.usage() == {}
    asyncio.run(run())

def test_adapter_failure_refunds():
    async def run():
        bot = make_bot(Adapter(fail=True))
        channel, author = Channel(), Author(2)
        await bot.on_message(Message(author, channel, "hello"))
        await bot.handle_job(queued_job(bot))
        assert bot.limits.usage() == {}  # #8
        assert "went wrong" in channel.threads[0].sent[0][0]
    asyncio.run(run())

def test_owner_queue_cap_and_private_thread_and_members_intent():
    async def run():
        bot = make_bot(private_threads=True, mod_role_ids={9})
        assert bot.intents.members is True  # #24
        channel, owner = Channel(), Author(1, "Owner")
        await bot.on_message(Message(owner, channel, "hello"))
        assert channel.threads[0].type == "private"  # #5
        assert channel.threads[0].added == [1]
        assert not bot.questions.queue.empty()
        bot2 = make_bot()
        for i in range(10):
            await bot2.questions.submit(i, key=1, max_per_key=10)
        channel2 = Channel()
        await bot2.on_message(Message(Author(1, "Owner"), channel2, "hello"))
        assert channel2.threads == []  # #21 owner cap
    asyncio.run(run())

def test_filter_evasion_attachments_and_name():
    assert is_blocked("b4dw0rd", ["badword"])  # leet #11
    assert is_blocked("bаdword", ["badword"])  # homoglyph
    assert looks_like_spam("join discord.gg/abc")
    assert not attachments_ok([{"size": 1, "content_type": None, "filename": "x.png"}])[0]
    assert not attachments_ok([{"size": 0, "content_type": "image/png", "filename": "x.png"}])[0]
    assert not attachments_ok([{"size": 1, "content_type": "image/png", "filename": "x.exe"}])[0]
    assert clean_name("Evil\u202e `name`") == "Evil name"  # #23

def test_new_tier_automatic_for_roleless_member():
    class Role:
        def __init__(self, name, rid): self.name, self.id = name, rid
    config = Config(new_role_ids={7})
    assert tier_of(Author(2, roles=[Role("@everyone", 10)]), config) == "new"  # #6
    assert tier_of(Author(2, roles=[Role("regulars", 8)]), config) == "regular"
    assert tier_of(Author(2, roles=[Role("newbie", 7)]), config) == "new"

def test_limits_no_entry_on_check_refund_keeps_cooldown():
    t = LimitTracker(60, {"regular": 20}, owner_id=1)
    for uid in range(10000):
        t.check(uid, "regular", 1, now=1000)
    assert dict(t.daily) == {}  # #13
    t.record(2, 1, now=1000)
    t.refund(2, 1)
    assert t.usage() == {}
    assert not t.check(2, "regular", 1, now=1030)[0]  # cooldown kept (#2)

def test_limits_file_permissions_and_corrupt_warning(caplog=None):
    with tempfile.TemporaryDirectory() as folder:
        path = os.path.join(folder, "limits.json")
        t = LimitTracker(0, {"regular": 20}, owner_id=1, path=path)
        t.record(2, 1, now=1000)
        assert stat.S_IMODE(os.stat(path).st_mode) == 0o600  # #14
        open(path, "w").write("not json")
        records = []
        handler = logging.Handler()
        handler.emit = records.append
        logging.getLogger().addHandler(handler)
        try:
            LimitTracker(0, {"regular": 20}, owner_id=1, path=path)
        finally:
            logging.getLogger().removeHandler(handler)
        assert any("unreadable" in r.getMessage() for r in records)

def test_config_warnings_and_private_threads():
    env = {"GLOBAL_DAILY_LIMIT": "0", "COOLDOWN_SECONDS": "0",
           "DAILY_LIMIT_NEW": "0", "PRIVATE_THREADS": "1"}
    old = {k: os.environ.get(k) for k in env}
    os.environ.update(env)
    records = []
    handler = logging.Handler()
    handler.emit = records.append
    logging.getLogger().addHandler(handler)
    try:
        config = Config.from_env()
    finally:
        logging.getLogger().removeHandler(handler)
        for key, value in old.items():
            os.environ.pop(key, None) if value is None else os.environ.update({key: value})
    assert config.private_threads is True
    assert len([r for r in records if r.levelno == logging.WARNING]) >= 3  # #20

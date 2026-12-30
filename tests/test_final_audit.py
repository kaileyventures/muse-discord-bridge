import asyncio, os, sys, time
sys.path.insert(0, "src")
sys.path.insert(0, "tests")
# Reuse the fake discord from the security audit tests (same module object).
from test_security_audit import Adapter, Author, Channel, FakeThread, Message, make_bot, queued_job
from bridge.config import Config
from bridge.filter import attachments_ok, looks_like_spam
from bridge.limits import LimitTracker

def test_private_thread_is_really_private_and_adds_asker():
    async def run():
        bot = make_bot(private_threads=True)
        channel, author = Channel(), Author(2)
        seen = {}
        original = channel.create_thread
        async def create_thread(name=None, message=None, type=None, invitable=True):
            seen.update(message=message, type=type)
            thread = await original(name=name, message=message, type=type)
            thread.added = []
            async def add_user(user):
                thread.added.append(user.id)
            thread.add_user = add_user
            return thread
        channel.create_thread = create_thread
        await bot.on_message(Message(author, channel, "secret question"))
        # Passing message= makes discord.py create a PUBLIC thread.
        assert seen["message"] is None and seen["type"] == "private"
        assert channel.threads[0].added == [2]
        assert not bot.questions.queue.empty()
    asyncio.run(run())

def test_concurrent_messages_cannot_race_past_queue_cap():
    async def run():
        bot = make_bot()
        channel, author = Channel(), Author(2)
        original = channel.create_thread
        async def slow_create(name=None, message=None, type=None, invitable=True):
            await asyncio.sleep(0.01)
            return await original(name=name, message=message, type=type)
        channel.create_thread = slow_create
        await asyncio.gather(*(
            bot.on_message(Message(author, channel, f"q{i}")) for i in range(6)))
        assert len(channel.threads) == 3  # cap 3, no thread spam race
        assert bot.questions.queue.qsize() == 3
    asyncio.run(run())

def test_send_failure_and_non_text_reply_refund():
    async def run():
        bot = make_bot(Adapter(reply={"secret": "repr"}))
        channel, author = Channel(), Author(2)
        await bot.on_message(Message(author, channel, "hello"))
        await bot.handle_job(queued_job(bot))
        assert bot.limits.usage() == {}
        assert "empty reply" in channel.threads[0].sent[0][0]
        bot2 = make_bot()
        channel2, author2 = Channel(), Author(3)
        await bot2.on_message(Message(author2, channel2, "hello"))
        job = queued_job(bot2)
        async def fail_send(text, **kwargs):
            raise __import__("discord").HTTPException("nope")
        job[1].send = fail_send
        await bot2.handle_job(job)
        assert bot2.limits.usage() == {}  # answer never arrived, refunded
    asyncio.run(run())

def test_owner_does_not_claim_unknown_thread():
    async def run():
        bot = make_bot()
        thread, owner = FakeThread(77), Author(1, "Owner")
        await bot.on_message(Message(owner, thread, "owner follow up"))
        assert 77 not in bot.thread_owners
    asyncio.run(run())

def test_future_last_ask_does_not_lock_user_out():
    tracker = LimitTracker(60, {"regular": 20}, owner_id=1)
    now = time.time()
    tracker.last_ask[2] = now + 10 ** 9
    assert not tracker.check(2, "regular", now=now)[0]
    assert tracker.check(2, "regular", now=now + 61)[0]

def test_html_attachment_and_bare_invite_refused():
    assert not attachments_ok(
        [{"size": 10, "content_type": "text/html", "filename": "x.txt"}])[0]
    assert attachments_ok(
        [{"size": 10, "content_type": "text/plain", "filename": "x.txt"}])[0]
    assert looks_like_spam("join discord.gg now")

def test_config_typo_and_blocked_word_cap():
    old = {k: os.environ.get(k) for k in ("PRIVATE_THREADS", "BLOCKED_WORDS")}
    try:
        os.environ["PRIVATE_THREADS"] = "ture"
        try:
            Config.from_env()
            raise AssertionError("typo must not fall back to public threads")
        except SystemExit:
            pass
        os.environ["PRIVATE_THREADS"] = "1"
        os.environ["BLOCKED_WORDS"] = ",".join(f"w{i}" for i in range(2000))
        config = Config.from_env()
        assert config.private_threads is True
        assert len(config.blocked_words) == 500
    finally:
        for key, value in old.items():
            os.environ.pop(key, None) if value is None else os.environ.update({key: value})

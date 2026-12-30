import asyncio, json, os, sys, tempfile, time
sys.path.insert(0, "src")
sys.path.insert(0, "tests")
# Reuse the fake discord from the security audit tests (same module object,
# so isinstance(thread, discord.Thread) behaves like the real thing).
from test_security_audit import Author, Channel, FakeThread, Message, make_bot
from bridge.bot import BridgeBot
from bridge.config import Config
from bridge.filter import attachments_ok
from bridge.limits import LimitTracker
from bridge.queue_manager import QuestionQueue

def test_attachment_size_and_type_exact():
    for bad in ({"size": -5, "content_type": "image/png", "filename": "x.png"},
                {"size": True, "content_type": "image/png", "filename": "x.png"},
                {"size": "5", "content_type": "image/png", "filename": "x.png"},
                {"size": 5, "content_type": "image/evil", "filename": "x.png"},
                {"size": 5, "content_type": "text/plainx", "filename": "x.txt"},
                {"size": 5, "content_type": "image/png", "filename": "x.jpg"}):
        assert not attachments_ok([bad])[0], bad
    assert attachments_ok([{"size": 5, "content_type": "image/jpeg",
                            "filename": "x.jpg"}])[0]
    assert attachments_ok([{"size": 5, "content_type": "text/plain; charset=utf-8",
                            "filename": "x.txt"}])[0]

def test_queue_full_submit_leaks_no_per_key():
    async def run():
        q = QuestionQueue(maxsize=1)
        assert await q.submit("a", key=1, max_per_key=3)
        assert not await q.submit("b", key=2, max_per_key=3)
        assert 2 not in q.per_key
    asyncio.run(run())

def test_limit_command_guards_and_dm_reply():
    async def run():
        bot, owner, channel = make_bot(), Author(1), Channel()
        await bot.on_message(Message(owner, channel, "!bridge limit <@2> <@3> 50"))
        assert 2 not in bot.limits.overrides  # two mentions: usage, no pick
        await bot.on_message(Message(owner, channel, "!bridge limit <@" + "9" * 5000 + "> 50"))
        assert not bot.limits.overrides  # giant fake id: no crash
        await bot.on_message(Message(owner, channel, "!bridge limit <@2> 50"))
        assert bot.limits.overrides[2] == 50
        assert owner.sent and "set to 50" in owner.sent[-1][0]  # DM, not public
        assert not channel.sent
    asyncio.run(run())

def test_bridgefoo_is_a_question_not_command():
    async def run():
        bot, channel = make_bot(), Channel()
        await bot.on_message(Message(Author(2), channel, "!bridgefoo hello"))
        assert len(channel.threads) == 1  # queued as a normal question
    asyncio.run(run())

def test_global_inflight_reserve_no_thread_spam():
    async def run():
        bot, channel = make_bot(), Channel()
        bot.questions = QuestionQueue(maxsize=2)
        bot.inflight = {7: 1, 8: 1}  # two thread creations already racing
        await bot.on_message(Message(Author(2), channel, "hello"))
        assert channel.threads == []  # refused before opening a thread
    asyncio.run(run())

def test_followup_stays_in_same_thread():
    async def run():
        bot, channel, author = make_bot(), Channel(), Author(2)
        await bot.on_message(Message(author, channel, "first"))
        thread = channel.threads[0]
        await bot.on_message(Message(author, thread, "follow-up"))
        assert len(channel.threads) == 1  # no new thread for the follow-up
        assert bot.questions.queue.qsize() == 2
        await bot.on_message(Message(Author(3), thread, "hijack"))
        assert bot.questions.queue.qsize() == 2  # other member refused
    asyncio.run(run())

def test_one_bad_limits_entry_keeps_the_rest():
    with tempfile.TemporaryDirectory() as folder:
        path = os.path.join(folder, "limits.json")
        import time
        today = time.strftime("%Y-%m-%d", time.gmtime())
        json.dump({"day": today, "daily": {"2": 3, "bad": "x", "4": -1},
                   "overrides": {"2": 50, "x": 1}, "history": {"nope": 5},
                   "last_ask": {"2": 1}}, open(path, "w"))
        t = LimitTracker(0, {"regular": 20}, owner_id=1, path=path)
        assert t.daily[2] == 3 and t.overrides[2] == 50 and 4 not in t.daily

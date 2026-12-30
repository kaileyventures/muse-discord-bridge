import asyncio, os, sys
sys.path.insert(0, "src")
from bridge.queue_manager import QuestionQueue
from bridge.limits import LimitTracker
from bridge.filter import is_blocked, looks_like_spam
from bridge.report import daily_report
from bridge.config import Config

def test_worker_survives_bad_job():
    async def run():
        q = QuestionQueue(); seen = []
        async def handler(job):
            if job == 1:
                raise RuntimeError("boom")
            seen.append(job)
        task = asyncio.create_task(q.worker(handler))
        await q.submit(1); await q.submit(2); await q.queue.join()
        task.cancel()
        return seen
    assert asyncio.run(run()) == [2]

def test_queue_full_does_not_block():
    async def run():
        q = QuestionQueue(maxsize=1)
        assert await q.submit(1)
        assert not await asyncio.wait_for(q.submit(2), timeout=1)
    asyncio.run(run())

def test_limits_missing_regular_and_no_owner():
    t = LimitTracker(0, {"new": 1}, owner_id=0)
    assert t.check(5, "regular", 1, now=1000)[0]  # no KeyError
    t2 = LimitTracker(60, {"regular": 20}, owner_id=0)
    t2.record(0, 1, now=1000)
    assert not t2.check(0, "regular", 1, now=1030)[0]  # user 0 is not owner

def test_refund_gives_question_back():
    t = LimitTracker(60, {"regular": 1}, owner_id=1)
    t.record(2, 1, now=1000)
    assert not t.check(2, "regular", 1, now=2000)[0]
    t.refund(2, 1)
    assert t.check(2, "regular", 1, now=2000)[0]

def test_filter_case_insensitive():
    assert is_blocked("hello", ["HELLO"])
    assert looks_like_spam("HTTP a HTTP b HTTP c")

def test_report_capped():
    out = daily_report({i: 1 for i in range(100)})
    assert len(out) < 2000 and "more user" in out

def test_config_bad_env_and_token_hidden():
    os.environ["OWNER_ID"] = "not-a-number"
    try:
        Config.from_env()
        assert False, "should exit"
    except SystemExit:
        pass
    finally:
        del os.environ["OWNER_ID"]
    assert "secret" not in repr(Config(token="secret"))

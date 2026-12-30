import asyncio, sys
sys.path.insert(0, "src")
from bridge.queue_manager import QuestionQueue
from bridge.filter import is_blocked, looks_like_spam
from bridge.report import daily_report
from bridge.limits import LimitTracker, question_weight

def test_queue_order_and_kill():
    async def run():
        q = QuestionQueue(); seen = []
        task = asyncio.create_task(q.worker(lambda job: seen.append(job) or asyncio.sleep(0)))
        await q.submit(1); await q.submit(2); await q.queue.join()
        q.kill(); await q.submit(3); await q.queue.join()
        q.revive(); await q.submit(4); await q.queue.join()
        task.cancel()
        return seen
    assert asyncio.run(run()) == [1, 2, 4]

def test_filter():
    assert is_blocked("Hello BADWORD", ["badword"])
    assert not is_blocked("hello there", ["badword"])
    assert looks_like_spam("http a http b http c")
    assert looks_like_spam("a" * 30)
    assert not looks_like_spam("how do I reset my password please")

def test_report():
    assert daily_report({}) == "No usage today."
    out = daily_report({2: 5, 3: 9})
    assert out.index("user 3") < out.index("user 2")
    assert "Total weighted questions: 14" in out

def test_weight_edges():
    assert question_weight("x" * 800) == 1
    assert question_weight("x" * 801) == 2
    assert question_weight("hi", True) == 2

def test_unknown_tier_uses_regular():
    t = LimitTracker(0, {"new": 5, "regular": 2, "mod": 100}, owner_id=1)
    t.record(9, 2, now=1000)
    assert not t.check(9, "strange", 1, now=2000)[0]

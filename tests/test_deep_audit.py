import asyncio, os, sys, tempfile
sys.path.insert(0, "src")
from bridge.queue_manager import QuestionQueue
from bridge.limits import LimitTracker, question_weight, tier_of
from bridge.filter import attachments_ok, is_blocked, looks_like_spam
from bridge.report import daily_report
from bridge.config import Config

def test_filter_boundaries_and_evasion():
    assert not is_blocked("class discussion", ["ass"])  # no substring false positive
    assert is_blocked("b.a.d.w.o.r.d here", ["badword"])  # separator evasion caught
    assert is_blocked("bad word here", ["bad word"])
    assert not is_blocked("what is http and https", ["badword"])
    assert not looks_like_spam("what is http and https")  # bare words are not links
    assert looks_like_spam("hi @everyone look")
    assert looks_like_spam(" ".join(f"<@{i}>" for i in range(6)))

def test_attachment_checks():
    ok = [{"size": 100, "content_type": "image/png", "filename": "x.png"}]
    assert attachments_ok(ok)[0]
    assert not attachments_ok(ok * 6)[0]  # too many
    assert not attachments_ok([{"size": 11 * 1024 * 1024, "content_type": "image/png", "filename": "x.png"}])[0]
    assert not attachments_ok([{"size": 10, "content_type": "application/x-msdownload", "filename": "x.exe"}])[0]

def test_role_id_beats_role_name_spoof():
    class Role:
        def __init__(self, name, rid): self.name, self.id = name, rid
    class Member:
        roles = [Role("mod", 999)]  # self-made role named mod
    config = Config(mod_role_ids={123})
    assert tier_of(Member(), config) == "regular"
    Member.roles = [Role("anything", 123)]
    assert tier_of(Member(), config) == "mod"
    Member.roles = [Role("mod", 999)]
    assert tier_of(Member()) == "mod"  # name fallback when no IDs configured

def test_queue_kill_drains_and_per_user_cap():
    async def run():
        q = QuestionQueue(maxsize=0)  # 0 must not mean unlimited
        assert q.queue.maxsize == 1
        q = QuestionQueue()
        assert await q.submit("a", key=7, max_per_key=2)
        assert await q.submit("b", key=7, max_per_key=2)
        assert not await q.submit("c", key=7, max_per_key=2)  # per-user cap
        assert await q.submit("d", key=8, max_per_key=2)
        dropped = q.kill()
        assert dropped == ["a", "b", "d"]  # returned so caller can refund
        assert not await q.submit("e")  # stopped queue refuses, no silent drop
        q.revive()
        assert await q.submit("e")
    asyncio.run(run())

def test_worker_drops_with_refund_callback():
    async def run():
        q = QuestionQueue(); dropped = []
        await q.submit("job")
        q.enabled = False  # killed after submit, before worker picked it up
        task = asyncio.create_task(q.worker(lambda job: asyncio.sleep(0),
                                            lambda job: dropped.append(job) or asyncio.sleep(0)))
        await q.queue.join(); task.cancel()
        return dropped
    assert asyncio.run(run()) == ["job"]

def test_global_cap_and_refund_after_midnight():
    t = LimitTracker(0, {"regular": 20}, owner_id=1, global_limit=3)
    t.record(2, 3, now=1000)
    assert not t.check(3, "regular", 1, now=1000)[0]  # whole-server cap
    t.day = "2000-01-01"  # simulate yesterday's record refunded today
    t.refund(2, 3)
    assert t.usage() == {} and t.check(2, "regular", 1, now=1000)[0]

def test_limits_persistence_roundtrip():
    with tempfile.TemporaryDirectory() as folder:
        path = os.path.join(folder, "limits.json")
        t = LimitTracker(60, {"regular": 2}, owner_id=1, path=path)
        t.record(2, 2, now=1000)
        again = LimitTracker(60, {"regular": 2}, owner_id=1, path=path)
        assert again.usage() == {2: 2}  # restart does not reset the day
        assert not again.check(2, "regular", 1, now=5000)[0]
        open(path, "w").write("not json")
        assert LimitTracker(60, {"regular": 2}, owner_id=1, path=path).usage() == {}

def test_config_new_env_and_bad_ids():
    env = {"OWNER_ID": "5", "ALLOWED_CHANNELS": "10, 11", "MOD_ROLE_IDS": "123",
           "DAILY_LIMIT_REGULAR": "7", "GLOBAL_DAILY_LIMIT": "50",
           "COOLDOWN_SECONDS": "999999999"}
    old = {k: os.environ.get(k) for k in env}
    os.environ.update(env)
    try:
        config = Config.from_env()
        assert config.mod_role_ids == {123} and config.daily_limits["regular"] == 7
        assert config.global_daily_limit == 50 and config.cooldown_seconds == 86400
        os.environ["ALLOWED_CHANNELS"] = "0"
        try:
            Config.from_env(); assert False, "channel 0 must be refused"
        except SystemExit:
            pass
    finally:
        for key, value in old.items():
            os.environ.pop(key, None) if value is None else os.environ.update({key: value})

def test_report_and_weight_edges():
    assert daily_report({2: 0}) == "No usage today."  # refunded users not listed
    assert question_weight("hi", 3) == 3
    assert question_weight("hi", 1) == 2

def test_clock_skew_cooldown_not_huge():
    t = LimitTracker(60, {"regular": 20}, owner_id=1)
    t.record(2, 1, now=5000)  # last ask in the future, clock moved back
    allowed, reason = t.check(2, "regular", 1, now=1000)
    assert not allowed and reason == "cooldown 60s left"

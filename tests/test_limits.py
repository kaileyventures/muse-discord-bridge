import sys
sys.path.insert(0, "src")
from bridge.limits import LimitTracker, question_weight
from bridge.filter import is_blocked, looks_like_spam
from bridge.report import daily_report

def test_cooldown():
    t = LimitTracker(60, {"new": 5, "regular": 20, "mod": 100}, owner_id=1)
    assert t.check(2, "regular", 1, now=1000)[0]
    t.record(2, 1, now=1000)
    assert not t.check(2, "regular", 1, now=1030)[0]
    assert t.check(2, "regular", 1, now=1061)[0]

def test_daily_and_tiers():
    t = LimitTracker(0, {"new": 5, "regular": 20, "mod": 100}, owner_id=1)
    for i in range(5):
        assert t.check(2, "new", 1, now=1000 + i)[0]
        t.record(2, 1, now=1000 + i)
    assert not t.check(2, "new", 1, now=2000)[0]
    assert t.check(3, "mod", 3, now=2000)[0]

def test_owner_exempt():
    t = LimitTracker(60, {"new": 5, "regular": 20, "mod": 100}, owner_id=1)
    for i in range(50):
        assert t.check(1, "new", 3, now=1000)[0]
        t.record(1, 3, now=1000)

def test_weight_filter_report():
    assert question_weight("hi") == 1
    assert question_weight("x" * 900) == 2
    assert question_weight("x" * 2500, True) == 3
    assert is_blocked("badword here", ["badword"])
    assert looks_like_spam("http http http")
    assert "user 2: 5" in daily_report({2: 5})

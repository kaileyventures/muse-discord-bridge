import asyncio, json, os, sys, tempfile, time, types
sys.path.insert(0, "src")

# Minimal fake discord, same pattern as test_security_audit.py.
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
sys.modules.setdefault("discord", fake)

from bridge.bot import BridgeBot
from bridge.config import Config
from bridge.limits import LimitTracker
from bridge.report import weekly_report

def day(offset=0):
    return time.strftime("%Y-%m-%d", time.gmtime(time.time() + offset * 86400))

class Author:
    def __init__(self, uid, name="Member"):
        self.id, self.display_name, self.bot = uid, name, False
        self.roles, self.sent = [], []
    async def send(self, text, **kwargs):
        self.sent.append((text, kwargs))

class Channel:
    def __init__(self, cid=10):
        self.id, self.parent_id, self.sent = cid, None, []
    async def send(self, text, **kwargs):
        self.sent.append((text, kwargs))

class Message:
    def __init__(self, author, channel, content):
        self.author, self.channel = author, channel
        self.content, self.attachments = content, []

def make_bot():
    config = Config(owner_id=1, allowed_channels={10}, cooldown_seconds=0)
    return BridgeBot(config, adapter=object())

def test_override_beats_tier_and_reset_restores():
    t = LimitTracker(0, {"new": 5, "regular": 20, "mod": 100}, owner_id=1)
    t.set_override(2, 2)
    t.record(2, 2)
    allowed, reason = t.check(2, "mod", 1)  # mod tier is 100, override wins
    assert not allowed and "daily limit 2" in reason
    t.set_override(2, 50)  # raise above tier works too
    assert t.check(2, "new", 1)[0]
    assert t.clear_override(2) is True
    assert t.clear_override(2) is False  # already gone
    assert not t.check(2, "new", 4)[0]  # back to tier 5, used 2

def test_override_zero_blocks_and_bad_values_refused():
    t = LimitTracker(0, {"regular": 20}, owner_id=1)
    t.set_override(2, 0)
    assert not t.check(2, "regular", 1)[0]
    for bad in (-1, 100001, 1.5, "5", True):
        try:
            t.set_override(2, bad)
        except ValueError:
            pass
        else:
            raise AssertionError(f"accepted bad override {bad!r}")
    assert t.overrides == {2: 0}  # bad attempts changed nothing

def test_override_and_history_survive_reload_and_day_change():
    with tempfile.TemporaryDirectory() as folder:
        path = os.path.join(folder, "limits.json")
        t = LimitTracker(0, {"regular": 20}, owner_id=1, path=path)
        t.set_override(2, 7)
        t.record(2, 3)
        # Rewrite the file as if it was saved yesterday.
        data = json.load(open(path))
        data["day"] = day(-1)
        json.dump(data, open(path, "w"))
        t2 = LimitTracker(0, {"regular": 20}, owner_id=1, path=path)
        assert t2.overrides == {2: 7}          # override kept
        assert t2.usage() == {}                # today starts fresh
        weekly = dict(t2.weekly())
        assert weekly[day(-1)] == 3            # yesterday archived
        assert weekly[day()] == 0
        assert len(weekly) == 7

def test_weekly_tracks_record_refund_and_rollover():
    t = LimitTracker(0, {"regular": 20}, owner_id=1)
    t.history[day(-8)] = 99   # older than a week: pruned on rollover
    t.history[day(-2)] = 4
    t.record(2, 3)
    t.record(3, 1)
    t.refund(2, 3)
    t.refund(2, 3)            # double refund must not eat user 3's count
    weekly = t.weekly()
    assert [d for d, _ in weekly] == [day(i) for i in range(-6, 1)]
    assert dict(weekly)[day(-2)] == 4
    assert dict(weekly)[day()] == 1
    # Simulate midnight: yesterday's live total becomes history.
    t.day, t.daily = day(-1), {2: 6}
    from collections import defaultdict
    t.daily = defaultdict(int, t.daily)
    assert dict(t.weekly())[day(-1)] == 6
    assert day(-8) not in dict(t.weekly())

def test_weekly_report_chart_scales_and_totals():
    text = weekly_report([("2026-12-24", 0), ("2026-12-25", 5),
                          ("2026-12-26", 10)])
    lines = text.splitlines()
    assert lines[1] == "2026-12-24 0"                    # no bar for zero
    assert lines[2] == "2026-12-25 " + "█" * 10 + " 5"   # half of peak
    assert lines[3] == "2026-12-26 " + "█" * 20 + " 10"  # peak day full
    assert lines[-1] == "Total weighted questions: 15"
    assert "0" in weekly_report([(day(), 0)])             # all-zero week
    assert weekly_report([]) == "No usage this week."

def test_owner_limit_and_weekly_commands():
    async def run():
        bot = make_bot()
        channel, owner, member = Channel(), Author(1, "Owner"), Author(2)
        await bot.on_message(Message(owner, channel, "!bridge limit <@2> 3"))
        assert bot.limits.overrides == {2: 3}
        assert "set to 3" in owner.sent[-1][0]  # DM: limit is private
        await bot.on_message(Message(owner, channel, "!bridge limit <@!2> reset"))
        assert bot.limits.overrides == {}
        assert "removed" in owner.sent[-1][0]
        await bot.on_message(Message(owner, channel, "!bridge limit reset <@2>"))
        assert "had no" in owner.sent[-1][0]
        for bad in ("!bridge limit", "!bridge limit <@2>",
                    "!bridge limit <@2> -5", "!bridge limit <@2> lots",
                    "!bridge limit 2 5", "!bridge limit <@2> 5 extra"):
            await bot.on_message(Message(owner, channel, bad))
            assert owner.sent[-1][0].startswith("Usage:"), bad
        assert bot.limits.overrides == {}  # bad commands changed nothing
        bot.limits.record(2, 2)
        await bot.on_message(Message(owner, channel, "!bridge weekly"))
        assert "Weekly usage" in owner.sent[-1][0]     # DM, not channel
        assert day() in owner.sent[-1][0]
        # Members cannot use any of these; nothing changes, no reply.
        sent_before = len(channel.sent)
        await bot.on_message(Message(member, channel, "!bridge limit <@2> 999"))
        await bot.on_message(Message(member, channel, "!bridge weekly"))
        assert bot.limits.overrides == {}
        assert len(channel.sent) == sent_before
        assert bot.questions.queue.empty()  # commands are not questions
    asyncio.run(run())

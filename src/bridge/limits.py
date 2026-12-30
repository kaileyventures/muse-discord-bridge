"""Cooldown, daily limits, role tiers, question weighting."""
import time
from collections import defaultdict

def question_weight(text: str, has_file: bool = False) -> int:
    weight = 1
    if len(text) > 800:
        weight += 1
    if len(text) > 2000 or has_file:
        weight += 1
    return min(weight, 3)

class LimitTracker:
    def __init__(self, cooldown_seconds=60, daily_limits=None, owner_id=0):
        self.cooldown = cooldown_seconds
        self.daily_limits = daily_limits or {"new": 5, "regular": 20, "mod": 100}
        self.owner_id = owner_id
        self.last_ask = {}
        self.daily = defaultdict(int)
        self.day = time.strftime("%Y-%m-%d")

    def _roll_day(self):
        today = time.strftime("%Y-%m-%d")
        if today != self.day:
            self.day = today
            self.daily.clear()

    def check(self, user_id: int, tier: str, weight: int = 1, now=None):
        """Return (allowed, reason). Owner is exempt."""
        if user_id == self.owner_id:
            return True, "owner"
        self._roll_day()
        now = time.time() if now is None else now
        last = self.last_ask.get(user_id, 0)
        if now - last < self.cooldown:
            return False, f"cooldown {int(self.cooldown - (now - last))}s left"
        limit = self.daily_limits.get(tier, self.daily_limits["regular"])
        if self.daily[user_id] + weight > limit:
            return False, f"daily limit {limit} reached"
        return True, "ok"

    def record(self, user_id: int, weight: int = 1, now=None):
        if user_id == self.owner_id:
            return
        self._roll_day()
        self.last_ask[user_id] = time.time() if now is None else now
        self.daily[user_id] += weight

    def usage(self):
        self._roll_day()
        return dict(self.daily)

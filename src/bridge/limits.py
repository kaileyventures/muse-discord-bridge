"""Cooldown, daily limits, role tiers, question weighting."""
import math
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
        self.cooldown = max(0, cooldown_seconds)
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
            self.last_ask.clear()

    def check(self, user_id: int, tier: str, weight: int = 1, now=None):
        """Return (allowed, reason). Owner is exempt."""
        if self.owner_id and user_id == self.owner_id:
            return True, "owner"
        self._roll_day()
        now = time.time() if now is None else now
        last = self.last_ask.get(user_id, 0)
        if now - last < self.cooldown:
            return False, f"cooldown {math.ceil(self.cooldown - (now - last))}s left"
        limit = self.daily_limits.get(tier, self.daily_limits.get("regular", 20))
        if self.daily[user_id] + weight > limit:
            return False, f"daily limit {limit} reached"
        return True, "ok"

    def record(self, user_id: int, weight: int = 1, now=None):
        if self.owner_id and user_id == self.owner_id:
            return
        self._roll_day()
        self.last_ask[user_id] = time.time() if now is None else now
        self.daily[user_id] += weight

    def usage(self):
        self._roll_day()
        return dict(self.daily)

    def refund(self, user_id: int, weight: int = 1):
        """Give back a recorded question that never got queued."""
        if self.owner_id and user_id == self.owner_id:
            return
        self.daily[user_id] = max(0, self.daily[user_id] - weight)
        self.last_ask.pop(user_id, None)

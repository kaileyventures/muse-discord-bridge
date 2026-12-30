"""Cooldown, daily limits, role tiers, question weighting."""
import json
import math
import os
import time
from collections import defaultdict

def question_weight(text: str, attachments=0) -> int:
    count = int(attachments) if isinstance(attachments, (int, bool)) else len(attachments or [])
    weight = 1
    if len(text) > 800:
        weight += 1
    if len(text) > 2000 or count >= 1:
        weight += 1
    if count >= 3:
        weight += 1
    return min(weight, 3)

def tier_of(member, config=None) -> str:
    """Role tier. If role IDs are configured they win over role names,
    so a self-made role named 'mod' cannot buy mod limits."""
    roles = getattr(member, "roles", []) or []
    ids = {getattr(role, "id", None) for role in roles}
    names = {role.name.lower() for role in roles if getattr(role, "name", None)}
    mod_ids = getattr(config, "mod_role_ids", None) or set()
    new_ids = getattr(config, "new_role_ids", None) or set()
    if (ids & mod_ids) if mod_ids else (names & {"mod", "moderator", "admin"}):
        return "mod"
    if (ids & new_ids) if new_ids else (names & {"new", "new member"}):
        return "new"
    return "regular"

class LimitTracker:
    def __init__(self, cooldown_seconds=60, daily_limits=None, owner_id=0,
                 global_limit=0, path=""):
        self.cooldown = max(0, cooldown_seconds)
        self.daily_limits = daily_limits or {"new": 5, "regular": 20, "mod": 100}
        self.owner_id = owner_id
        self.global_limit = max(0, global_limit or 0)  # 0 = no global cap
        self.path = path or ""
        self.last_ask = {}
        self.daily = defaultdict(int)
        self.day = time.strftime("%Y-%m-%d", time.gmtime())  # UTC day
        self._load()

    def _load(self):
        if not self.path:
            return
        try:
            with open(self.path) as handle:
                data = json.load(handle)
            if data.get("day") != self.day:
                return  # yesterday's usage does not carry over
            self.daily = defaultdict(int, {int(k): int(v) for k, v in data["daily"].items() if int(v) > 0})
            self.last_ask = {int(k): float(v) for k, v in data["last_ask"].items()}
        except Exception:
            pass  # missing or corrupt file: start fresh, never crash the bot

    def _save(self):
        if not self.path:
            return
        try:
            tmp = f"{self.path}.{os.getpid()}.tmp"
            with open(tmp, "w") as handle:
                json.dump({"day": self.day, "daily": dict(self.daily),
                           "last_ask": self.last_ask}, handle)
            os.replace(tmp, self.path)
        except OSError:
            pass

    def _roll_day(self) -> bool:
        today = time.strftime("%Y-%m-%d", time.gmtime())
        if today != self.day:
            self.day = today
            self.daily.clear()
            self.last_ask.clear()
            self._save()
            return True
        return False

    def check(self, user_id: int, tier: str, weight: int = 1, now=None):
        """Return (allowed, reason). Owner is exempt."""
        if self.owner_id and user_id == self.owner_id:
            return True, "owner"
        self._roll_day()
        weight = max(1, weight)
        now = time.time() if now is None else now
        elapsed = max(0, now - self.last_ask.get(user_id, 0))  # clock skew safe
        if elapsed < self.cooldown:
            return False, f"cooldown {math.ceil(self.cooldown - elapsed)}s left"
        if self.global_limit and sum(self.daily.values()) + weight > self.global_limit:
            return False, "daily limit for the whole server reached"
        limit = self.daily_limits.get(tier, self.daily_limits.get("regular", 20))
        if self.daily[user_id] + weight > limit:
            return False, f"daily limit {limit} reached"
        return True, "ok"

    def record(self, user_id: int, weight: int = 1, now=None):
        if self.owner_id and user_id == self.owner_id:
            return
        self._roll_day()
        self.last_ask[user_id] = time.time() if now is None else now
        self.daily[user_id] += max(1, weight)
        self._save()

    def usage(self):
        self._roll_day()
        return {user: count for user, count in self.daily.items() if count > 0}

    def refund(self, user_id: int, weight: int = 1):
        """Give back a recorded question that never got answered."""
        if self.owner_id and user_id == self.owner_id:
            return
        if self._roll_day():
            return  # recorded yesterday, already reset: nothing to give back
        self.daily[user_id] = max(0, self.daily[user_id] - max(1, weight))
        self.last_ask.pop(user_id, None)
        self._save()

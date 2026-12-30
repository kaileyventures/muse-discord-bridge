"""Cooldown, daily limits, role tiers, question weighting."""
import json
import logging
import math
import os
import tempfile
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
    # Audit #6: with NEW_ROLE_IDS set, a member with no real role yet
    # (fresh alt account, only @everyone) is new, not regular.
    if new_ids and not [r for r in roles if getattr(r, "name", "") != "@everyone"]:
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
            now = time.time()
            self.daily = defaultdict(int, {int(k): min(int(v), 100000)
                                           for k, v in list(data["daily"].items())[:10000]
                                           if int(k) > 0 and int(v) > 0})
            # Clamp future timestamps: a tampered/clock-skewed file must
            # not lock a user out of cooldown for years.
            self.last_ask = {int(k): min(float(v), now)
                             for k, v in list(data["last_ask"].items())[:10000]
                             if int(k) > 0 and math.isfinite(float(v))}
        except FileNotFoundError:
            pass  # first run
        except Exception:
            # Audit #14: never silently reset limits on a corrupt file.
            logging.warning("limits file %s unreadable, starting fresh", self.path)

    def _save(self):
        if not self.path:
            return
        self.daily = defaultdict(int, {u: c for u, c in self.daily.items() if c > 0})
        now = time.time()
        self.last_ask = {u: ts for u, ts in self.last_ask.items()
                         if now - ts < max(self.cooldown, 86400)}
        try:
            folder = os.path.dirname(os.path.abspath(self.path))
            fd, tmp = tempfile.mkstemp(dir=folder, suffix=".tmp")
            try:
                os.fchmod(fd, 0o600)  # user IDs inside: owner-only
                with os.fdopen(fd, "w") as handle:
                    json.dump({"day": self.day, "daily": dict(self.daily),
                               "last_ask": self.last_ask}, handle)
                os.replace(tmp, self.path)
            except BaseException:
                try:
                    os.unlink(tmp)
                except OSError:
                    pass
                raise
        except OSError:
            logging.warning("could not save limits file %s", self.path)

    def _roll_day(self) -> bool:
        today = time.strftime("%Y-%m-%d", time.gmtime())
        if today != self.day:
            self.day = today
            self.daily.clear()
            # last_ask kept: cooldown must not reset at midnight.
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
        last = self.last_ask.get(user_id, 0)
        if last > now:
            # Future timestamp = clock skew/tamper: restart the cooldown
            # from now, never lock the user out for years.
            last = self.last_ask[user_id] = now
        elapsed = max(0, now - last)
        if elapsed < self.cooldown:
            return False, f"cooldown {math.ceil(self.cooldown - elapsed)}s left"
        if self.global_limit and sum(self.daily.values()) + weight > self.global_limit:
            return False, "daily limit for the whole server reached"
        limit = self.daily_limits.get(tier, self.daily_limits.get("regular", 20))
        if self.daily.get(user_id, 0) + weight > limit:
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
        left = self.daily.get(user_id, 0) - max(1, weight)
        if left > 0:
            self.daily[user_id] = left
        else:
            self.daily.pop(user_id, None)
        # Cooldown stays (audit #2): a refund must not enable repeat spam.
        self._save()

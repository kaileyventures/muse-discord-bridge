"""Cooldown, daily limits, role tiers, question weighting, owner
per-user limit overrides and 7-day usage history."""
import json
import logging
import math
import os
import tempfile
import time
from collections import defaultdict
from datetime import date, timedelta

MAX_OVERRIDE = 100000  # sanity cap for an owner-set daily limit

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
        self.overrides = {}  # user_id -> owner-set daily limit (Phase 3)
        self.history = {}    # "YYYY-MM-DD" -> weighted total that day
        self.day = time.strftime("%Y-%m-%d", time.gmtime())  # UTC day
        self._load()

    def _prune_history(self):
        """Keep only the last 7 days, today included."""
        try:
            today = date.fromisoformat(self.day)
        except ValueError:
            self.history = {}
            return
        keep = {(today - timedelta(days=i)).isoformat() for i in range(7)}
        self.history = {d: c for d, c in self.history.items()
                        if d in keep and c > 0}

    def _load(self):
        if not self.path:
            return
        try:
            with open(self.path) as handle:
                data = json.load(handle)
            now = time.time()
            if not isinstance(data, dict):
                raise ValueError("limits file is not an object")
            # Overrides and history survive a day change; only today's
            # per-user usage is day-scoped. One tampered entry is skipped,
            # it must not wipe every other user's limits.
            def clean_map(raw, cap, allow_zero=False):
                out = {}
                if not isinstance(raw, dict):
                    return out
                for k, v in list(raw.items())[:10000]:
                    try:
                        uid, val = int(k), int(v)
                    except (TypeError, ValueError):
                        continue
                    if isinstance(v, bool) or uid <= 0 or val < 0 \
                            or (val == 0 and not allow_zero):
                        continue
                    out[uid] = min(val, cap)
                return out
            self.overrides = clean_map(data.get("overrides"), MAX_OVERRIDE, True)
            self.history = {}
            raw_history = data.get("history")
            if isinstance(raw_history, dict):
                for day, count in list(raw_history.items())[:100]:
                    try:
                        date.fromisoformat(day)
                        if isinstance(count, bool):
                            continue
                        count = int(count)
                    except (TypeError, ValueError):
                        continue
                    if count > 0:
                        self.history[day] = min(count, 10000000)
            daily = clean_map(data.get("daily"), 100000)
            if data.get("day") == self.day:
                self.daily = defaultdict(int, daily)
            elif daily:
                try:
                    date.fromisoformat(data.get("day", ""))
                    self.history.setdefault(data["day"], sum(daily.values()))
                except (ValueError, TypeError):
                    pass
            self._prune_history()
            # Clamp future timestamps: a tampered/clock-skewed file must
            # not lock a user out of cooldown for years.
            self.last_ask = {}
            raw_last = data.get("last_ask")
            if isinstance(raw_last, dict):
                for k, v in list(raw_last.items())[:10000]:
                    try:
                        uid, ts = int(k), float(v)
                    except (TypeError, ValueError):
                        continue
                    if uid > 0 and math.isfinite(ts):
                        self.last_ask[uid] = min(ts, now)
        except FileNotFoundError:
            pass  # first run
        except Exception:
            # Audit #14: never silently reset limits on a corrupt file.
            logging.warning("limits file %s unreadable, starting fresh", self.path)
            self.daily, self.last_ask = defaultdict(int), {}
            self.overrides, self.history = {}, {}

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
                               "last_ask": self.last_ask,
                               "overrides": self.overrides,
                               "history": self.history}, handle)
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
            # Archive the finished day for the weekly chart; the live
            # per-user total is authoritative over the running history.
            total = sum(self.daily.values())
            if total > 0:
                self.history[self.day] = total
            self.day = today
            self.daily.clear()
            self._prune_history()
            # last_ask kept: cooldown must not reset at midnight.
            # Overrides kept: they last until the owner resets them.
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
        # Owner override beats the role tier for that one user.
        limit = self.overrides.get(
            user_id, self.daily_limits.get(tier, self.daily_limits.get("regular", 20)))
        if self.daily.get(user_id, 0) + weight > limit:
            return False, f"daily limit {limit} reached"
        return True, "ok"

    def record(self, user_id: int, weight: int = 1, now=None):
        if self.owner_id and user_id == self.owner_id:
            return
        self._roll_day()
        self.last_ask[user_id] = time.time() if now is None else now
        self.daily[user_id] += max(1, weight)
        self.history[self.day] = self.history.get(self.day, 0) + max(1, weight)
        self._save()

    def set_override(self, user_id: int, limit: int):
        """Owner-set daily limit for one user; 0 blocks them."""
        if isinstance(limit, bool) or not isinstance(limit, int) \
                or not 0 <= limit <= MAX_OVERRIDE or user_id <= 0:
            raise ValueError("limit must be a whole number "
                             f"between 0 and {MAX_OVERRIDE}")
        self._roll_day()
        self.overrides[user_id] = limit
        self._save()

    def clear_override(self, user_id: int) -> bool:
        """Remove an override; True if one existed."""
        self._roll_day()
        existed = self.overrides.pop(user_id, None) is not None
        if existed:
            self._save()
        return existed

    def weekly(self):
        """[(day, weighted total)] for the last 7 days, oldest first.
        Today's total is the live per-user sum, never a stale copy."""
        self._roll_day()
        today = date.fromisoformat(self.day)
        days = [(today - timedelta(days=i)).isoformat()
                for i in range(6, -1, -1)]
        return [(day, sum(self.daily.values()) if day == self.day
                 else self.history.get(day, 0)) for day in days]

    def usage(self):
        self._roll_day()
        return {user: count for user, count in self.daily.items() if count > 0}

    def refund(self, user_id: int, weight: int = 1):
        """Give back a recorded question that never got answered."""
        if self.owner_id and user_id == self.owner_id:
            return
        if self._roll_day():
            return  # recorded yesterday, already reset: nothing to give back
        before = self.daily.get(user_id, 0)
        left = before - max(1, weight)
        if left > 0:
            self.daily[user_id] = left
        else:
            self.daily.pop(user_id, None)
        # Weekly chart counts answered questions only, same as daily;
        # only give back what was actually recorded for this user.
        removed = before - max(left, 0)
        self.history[self.day] = max(
            0, self.history.get(self.day, 0) - removed)
        if not self.history[self.day]:
            self.history.pop(self.day, None)
        # Cooldown stays (audit #2): a refund must not enable repeat spam.
        self._save()

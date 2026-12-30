"""Configuration from environment only. No secrets in code."""
import logging
import os
from dataclasses import dataclass, field

def _ids(name):
    return {int(x) for x in os.environ.get(name, "").split(",") if x.strip()}

def _private_threads() -> bool:
    # Typo must not silently fall back to public threads (privacy).
    value = os.environ.get("PRIVATE_THREADS", "").strip().lower()
    if value in ("", "0", "false", "no"):
        return False
    if value in ("1", "true", "yes"):
        return True
    raise SystemExit("PRIVATE_THREADS must be 1 or 0.")

@dataclass
class Config:
    token: str = field(default="", repr=False)
    owner_id: int = 0
    allowed_channels: set = field(default_factory=set)
    cooldown_seconds: int = 60
    daily_limits: dict = field(default_factory=lambda: {"new": 5, "regular": 20, "mod": 100})
    blocked_words: list = field(default_factory=list)
    mod_role_ids: set = field(default_factory=set)
    new_role_ids: set = field(default_factory=set)
    global_daily_limit: int = 500  # whole-server cap, 0 disables
    limits_file: str = ""  # optional JSON file so limits survive a restart
    private_threads: bool = False  # audit #5: private instead of public threads

    @classmethod
    def from_env(cls):
        try:
            owner_id = int(os.environ.get("OWNER_ID", "0"))
            allowed = _ids("ALLOWED_CHANNELS")
            mod_roles = _ids("MOD_ROLE_IDS")
            new_roles = _ids("NEW_ROLE_IDS")
            cooldown = int(os.environ.get("COOLDOWN_SECONDS", "60"))
            global_limit = int(os.environ.get("GLOBAL_DAILY_LIMIT", "500"))
            daily = {
                "new": int(os.environ.get("DAILY_LIMIT_NEW", "5")),
                "regular": int(os.environ.get("DAILY_LIMIT_REGULAR", "20")),
                "mod": int(os.environ.get("DAILY_LIMIT_MOD", "100")),
            }
        except ValueError:
            raise SystemExit("OWNER_ID, ALLOWED_CHANNELS, role IDs, cooldown and "
                             "daily limits in environment must be numbers.")
        if owner_id < 0 or any(x <= 0 for x in allowed | mod_roles | new_roles):
            raise SystemExit("OWNER_ID, channel IDs and role IDs must be positive numbers.")
        config = cls(
            token=os.environ.get("DISCORD_BOT_TOKEN", "").strip(),
            owner_id=owner_id,
            allowed_channels=allowed,
            cooldown_seconds=min(max(0, cooldown), 86400),
            daily_limits={k: min(max(0, v), 100000) for k, v in daily.items()},
            # Cap + dedupe: thousands of words made every message slow.
            blocked_words=list(dict.fromkeys(
                w.strip().lower()[:100]
                for w in os.environ.get("BLOCKED_WORDS", "").split(",")
                if w.strip()))[:500],
            mod_role_ids=mod_roles,
            new_role_ids=new_roles,
            global_daily_limit=min(max(0, global_limit), 1000000),
            limits_file=os.environ.get("LIMITS_FILE", "").strip(),
            private_threads=_private_threads(),
        )
        # Audit #20: a typo'd 0 must not silently remove a protection.
        if config.global_daily_limit == 0:
            logging.warning("GLOBAL_DAILY_LIMIT=0: whole-server cap is OFF")
        if config.cooldown_seconds == 0:
            logging.warning("COOLDOWN_SECONDS=0: per-user cooldown is OFF")
        for tier, limit in config.daily_limits.items():
            if limit == 0:
                logging.warning("daily limit for tier %s is 0: tier fully blocked", tier)
        return config


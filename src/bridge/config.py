"""Configuration from environment only. No secrets in code."""
import os
from dataclasses import dataclass, field

@dataclass
class Config:
    token: str = ""
    owner_id: int = 0
    allowed_channels: set = field(default_factory=set)
    cooldown_seconds: int = 60
    daily_limits: dict = field(default_factory=lambda: {"new": 5, "regular": 20, "mod": 100})
    blocked_words: list = field(default_factory=list)

    @classmethod
    def from_env(cls):
        return cls(
            token=os.environ.get("DISCORD_BOT_TOKEN", ""),
            owner_id=int(os.environ.get("OWNER_ID", "0")),
            allowed_channels={int(x) for x in os.environ.get("ALLOWED_CHANNELS", "").split(",") if x.strip()},
            cooldown_seconds=int(os.environ.get("COOLDOWN_SECONDS", "60")),
            blocked_words=[w.strip().lower() for w in os.environ.get("BLOCKED_WORDS", "").split(",") if w.strip()],
        )

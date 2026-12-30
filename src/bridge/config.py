"""Configuration from environment only. No secrets in code."""
import os
from dataclasses import dataclass, field

@dataclass
class Config:
    token: str = field(default="", repr=False)
    owner_id: int = 0
    allowed_channels: set = field(default_factory=set)
    cooldown_seconds: int = 60
    daily_limits: dict = field(default_factory=lambda: {"new": 5, "regular": 20, "mod": 100})
    blocked_words: list = field(default_factory=list)

    @classmethod
    def from_env(cls):
        try:
            owner_id = int(os.environ.get("OWNER_ID", "0"))
            allowed = {int(x) for x in os.environ.get("ALLOWED_CHANNELS", "").split(",") if x.strip()}
            cooldown = int(os.environ.get("COOLDOWN_SECONDS", "60"))
        except ValueError:
            raise SystemExit("OWNER_ID, ALLOWED_CHANNELS and COOLDOWN_SECONDS must be numbers.")
        return cls(
            token=os.environ.get("DISCORD_BOT_TOKEN", "").strip(),
            owner_id=owner_id,
            allowed_channels=allowed,
            cooldown_seconds=max(0, cooldown),
            blocked_words=[w.strip().lower() for w in os.environ.get("BLOCKED_WORDS", "").split(",") if w.strip()],
        )

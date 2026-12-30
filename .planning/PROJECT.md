# Project: muse-discord-bridge

## What This Is
A Discord bot that lets server members chat with the owner's Muse
personal agent from Discord, one thread per conversation, with cooldown
and daily limits so the owner's usage limit cannot be abused.

## Core Value
Members get real help from the owner's Muse; the owner keeps full
control of cost, channels, and the kill switch.

## Requirements

### Validated
- Thread-per-conversation Discord bot (`src/bridge/bot.py`)
- 60s cooldown, role daily limits (new 5, regular 20, mod 100), owner exempt
- Question weighting (long/file questions count 2-3)
- One-by-one queue, blocked-words and spam filter, daily usage report
- Kill switch and revive commands, allowlisted channels, env-only token

### Active
- Live Muse adapter wiring (stub in `src/bridge/adapter.py` today)
- Owner per-user limit override command
- Weekly usage chart

### Out of Scope
- Copying code from other Discord gateway projects - original code only
- Auto-approval of owner actions from Discord

## Key Decisions
| Decision | Rationale |
|---|---|
| 60s cooldown, 20/day regular | Abuse control without annoying members |
| Modular code, one job per file | Easy to read, test, and extend |
| Token from environment only | Never in code or chat |
| Adapter interface with stub | Live wiring needs owner's Discord bot first |

## Evolution
Update after each phase: validated requirements move up, decisions get
logged here, [STATE.md](STATE.md) tracks current position.

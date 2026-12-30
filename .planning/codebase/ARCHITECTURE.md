# Architecture

## Pattern
Event-driven Discord client with a job queue. One module per job.

## Flow
Discord message -> `bot.py` on_message -> channel allowlist check ->
`filter.py` blocked/spam check -> `limits.py` cooldown/daily check with
`question_weight` -> `queue_manager.py` one-by-one worker ->
`adapter.py` MuseAdapter.ask -> reply in thread. `report.py` formats
daily usage. `config.py` loads env config.

## Layers
- Entry: `main.py` calls `bot.run()`
- Bot: `src/bridge/bot.py` BridgeBot, tier_of, handle_job
- Domain: limits, filter, queue, report
- Integration: adapter interface, StubAdapter today

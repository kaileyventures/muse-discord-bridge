# Structure

```
muse-discord-bridge/
  main.py                  entry point
  requirements.txt         discord.py>=2.3
  .env.example             config template, no secrets
  banner-v2.svg               README banner
  src/bridge/
    config.py              env config
    limits.py              cooldown, daily limits, weighting
    filter.py              blocked words, spam check
    queue_manager.py       one-by-one queue, kill/revive
    report.py              daily usage report
    adapter.py             Muse adapter interface + stub
    bot.py                 Discord client, threads, commands
  tests/test_limits.py     unit tests
  .planning/               GSD project artifacts
```

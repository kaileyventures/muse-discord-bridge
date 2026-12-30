![muse-discord-bridge](assets/banner.webp)

# muse-discord-bridge

Chat with your Muse personal agent from Discord, with limits that keep
server use fair. Server members can ask questions, but cooldown and daily
limits stop anyone from burning the owner's allowance.

## Features

- Thread per conversation, files and photos both ways
- 1 minute cooldown per user, owner exempt
- Daily limits by role: new member 5, regular 20, mod 100
- Long or file questions count 2-3, small questions count 1
- One-by-one queue, no pile-up when many people ask at once
- Blocked words and spam filter
- Daily usage report for the owner: `!bridge report`
- Kill switch: `!bridge kill`, revive with `!bridge revive`
- Allowlisted channels only, token from environment only

## How it works

Discord message -> filter -> limit check -> queue -> Muse adapter -> reply
in thread. The adapter is a clean interface in `src/bridge/adapter.py`;
wire your own Muse connection there. Big actions still wait for owner
approval inside Muse, Discord users cannot approve them.

## Run

See [SETUP.md](SETUP.md). Short version: set environment variables from
`.env.example`, install `requirements.txt`, run `python3 main.py`.

## Project docs

- [ROADMAP.md](ROADMAP.md)
- [CHANGELOG.md](CHANGELOG.md)
- Planning detail: [.planning/PLAN.md](.planning/PLAN.md)

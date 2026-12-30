<p align="center">
  <img src="./banner-v2.svg" alt="discord-muse-bridge banner" width="100%" />
</p>

# muse-discord-bridge

Chat with your Muse personal agent from Discord, with limits that keep server use fair. Server members can ask questions and get answers in their own thread, while a cooldown and daily limits stop anyone from burning the owner's Muse allowance.

## What it is

muse-discord-bridge is a small, modular Python bot that connects a Discord server to your Muse agent. A member posts a question in an allowed channel, the bridge opens a thread for that conversation, checks the member's limits, queues the question, passes it to Muse through a clean adapter interface, and posts the reply back in the thread.

The owner keeps full control: no cooldown, no daily limit, only the owner can stop or revive the bridge and pull the daily usage report. Big actions still wait for owner approval inside Muse; Discord users cannot approve them.

## Features

- **Thread per conversation** - every question gets its own Discord thread, follow-ups stay in one place
- **Attachments both ways** - files and photos sent with a question are passed to Muse as attachment URLs
- **1 minute cooldown per user** - 60 seconds between questions, bot replies with seconds left
- **Daily limits by role** - new member 5, regular 20, mod 100, reset on a new day
- **Owner exempt** - no cooldown, no daily limit
- **Question weighting** - short counts 1, long (over 800 chars) counts 2, very long (over 2000 chars) or file counts 3, capped at 3
- **One-by-one queue** - questions answered in order, no pile-up
- **Spam and blocked-words filter** - blocked words, 3+ links, repeated-character spam refused before Muse
- **Daily usage report** - owner sees weighted usage per user
- **Kill switch** - owner stops and revives the bridge instantly
- **Allowlisted channels only** - bot ignores every other channel
- **Token from environment only** - never in code

## How to use

### Asking a question

1. Go to a channel where the bridge is allowed to work.
2. Post your question as a normal message. You can attach files or photos. Mentioning the bot is not required.
3. The bridge opens a thread named after you and posts the answer there.
4. Ask follow-ups inside that same thread.

If you ask again too soon, the bot tells you how many cooldown seconds are left. If you hit your daily limit, it tells you your tier limit.

### Commands

| Command | Who | What it does |
| --- | --- | --- |
| `!bridge report` | Owner only | Today's usage: weighted questions per user and total |
| `!bridge kill` | Owner only | Stops the bridge, new questions get a stopped reply |
| `!bridge revive` | Owner only | Starts the bridge again after a kill |

## How to install

### 1. Create the Discord bot

1. Open the [Discord Developer Portal](https://discord.com/developers/applications), choose **New Application**, name it e.g. `Muse`.
2. Open **Bot** in the left sidebar, choose **Reset Token**, copy the token. Keep it private: environment variable only, never code, chat, or screenshot.
3. Turn **Public Bot** off, so only you can add it to a server.
4. Leave **Require OAuth2 Code Grant** off.
5. Under **Privileged Gateway Intents**, turn **MESSAGE CONTENT INTENT** on. Without it the bot sees empty messages. Presence and Server Members intents are not needed.
6. Optionally set avatar/description. `assets/muse-icon.svg` works well as avatar.

### 2. Invite the bot

1. Developer Portal, **OAuth2**, then **URL Generator**.
2. Tick the `bot` scope only.
3. Tick permissions: View Channel, Send Messages, Embed Links, Attach Files, Read Message History, Add Reactions, Create Public Threads, Send Messages in Threads, Manage Threads.
4. Copy the generated URL, open it, pick your server, authorize.

### 3. Get your IDs

1. Discord **Settings**, **Advanced**, turn **Developer Mode** on.
2. Right-click your name, **Copy User ID** - this is `OWNER_ID`.
3. Right-click each allowed channel, **Copy Channel ID** - these go in `ALLOWED_CHANNELS`.

### 4. Configure environment

Copy values from `.env.example` into your environment:

```bash
export DISCORD_BOT_TOKEN="your-bot-token-here"
export OWNER_ID="your-discord-user-id"
export ALLOWED_CHANNELS="channel-id-1,channel-id-2"
export COOLDOWN_SECONDS="60"
export BLOCKED_WORDS="word1,word2"
```

### 5. Install and run

```bash
pip install -r requirements.txt
python3 main.py
```

Only dependency is `discord.py>=2.3`. Missing token exits with a clear message.

### 6. Wire the Muse adapter

Out of the box the bridge answers with a stub reply, so you can test Discord, limits, and queue first. For real answers, subclass `MuseAdapter` in `src/bridge/adapter.py` and implement `ask(text, attachments, user_id, thread_id)` returning reply text. Discord side never talks to Muse directly. See [SETUP.md](SETUP.md).

## Configuration

| Variable | Required | Default | Meaning |
| --- | --- | --- | --- |
| `DISCORD_BOT_TOKEN` | Yes | none | Bot token from Developer Portal |
| `OWNER_ID` | Yes | `0` | Your Discord user ID, exempt, owner commands |
| `ALLOWED_CHANNELS` | No | empty = all channels | Comma-separated channel IDs |
| `COOLDOWN_SECONDS` | No | `60` | Seconds between questions per user |
| `BLOCKED_WORDS` | No | empty | Comma-separated refused words |

Daily limits are `daily_limits` defaults in `src/bridge/config.py`. Role tiers match Discord role name, case-insensitive:

| Tier | Role names | Daily limit |
| --- | --- | --- |
| New member | `new`, `new member` | 5 |
| Regular | everyone else | 20 |
| Mod | `mod`, `moderator`, `admin` | 100 |
| Owner | your `OWNER_ID` | unlimited, no cooldown |

## Limits explained

| Rule | Value | Notes |
| --- | --- | --- |
| Cooldown | 60 seconds per user | Owner exempt, reply shows seconds left |
| Daily, new member | 5 weighted | Resets new day |
| Daily, regular | 20 weighted | Resets new day |
| Daily, mod | 100 weighted | Resets new day |
| Short question | counts 1 | Up to 800 chars, no file |
| Long question | counts 2 | Over 800 chars |
| Very long / file | counts 3 | Over 2000 chars or attachment, capped 3 |

Only questions passing filter and limit check are counted. Blocked or over-limit messages use no allowance.

## Architecture

How a question travels, step by step:

```mermaid
flowchart TD
    A["1. A member asks a question in Discord"]
    B["2. The bridge checks it<br/>Is it spam? Is the member within their limit?<br/>1 minute cooldown, daily question limit"]
    C{"3. Is the question allowed?"}
    D["No - the bridge replies politely<br/>Please wait, or the question is refused"]
    E["4. Yes - a thread opens for this question<br/>and it joins the queue, one by one"]
    F["5. Muse reads the question<br/>and prepares the answer"]
    G["6. The answer is posted<br/>in the member's thread"]
    A --> B --> C
    C -->|No| D
    C -->|Yes| E --> F --> G
```

In plain words: a member asks, the bridge first makes sure the question is fair and not spam, then Muse answers inside that member's own thread. If a member asks too often, they simply get a polite "please wait" instead of an answer, so nobody can use up the owner's limit.

The owner has separate simple commands to see the daily report, stop the bridge, or start it again. Members cannot use those commands.

| Module | Job |
| --- | --- |
| `src/bridge/bot.py` | Discord client, threads, commands, wiring |
| `src/bridge/config.py` | Environment configuration |
| `src/bridge/limits.py` | Cooldown, daily limits, tiers, weighting |
| `src/bridge/filter.py` | Blocked words and spam checks |
| `src/bridge/queue_manager.py` | One-by-one queue, kill switch state |
| `src/bridge/report.py` | Daily usage report text |
| `src/bridge/adapter.py` | Muse adapter interface and stub |

## Project structure

```text
muse-discord-bridge/
├── banner.svg                 <- README banner
├── README.md                  <- this file
├── SETUP.md                   <- short setup checklist
├── ROADMAP.md                 <- phases, planning links
├── CHANGELOG.md               <- Added / Fixed / Improved
├── main.py                    <- entry point
├── requirements.txt           <- discord.py>=2.3
├── .env.example               <- env template
├── .gitignore
├── assets/
│   ├── muse-icon.svg          <- Muse icon, color
│   └── muse-icon.png
├── src/
│   └── bridge/
│       ├── __init__.py
│       ├── adapter.py
│       ├── bot.py
│       ├── config.py
│       ├── filter.py
│       ├── limits.py
│       ├── queue_manager.py
│       └── report.py
├── tests/
│   └── test_limits.py
└── .planning/
    ├── PLAN.md
    ├── PROJECT.md
    ├── REQUIREMENTS.md
    ├── ROADMAP.md
    ├── STATE.md
    └── codebase/
        ├── ARCHITECTURE.md
        ├── CONCERNS.md
        ├── CONVENTIONS.md
        ├── STACK.md
        ├── STRUCTURE.md
        └── TESTING.md
```

## Security notes

- Token only in `DISCORD_BOT_TOKEN` env var. Never commit, paste in chat, or screenshot it.
- Keep **Public Bot** off so strangers cannot add your bot and spend your allowance.
- Set `ALLOWED_CHANNELS`; empty means bot answers in every visible channel.
- Owner commands only work for `OWNER_ID`.
- Adapter is the only path to Muse. Big actions wait for owner approval in Muse; Discord can never approve them.
- Replies trimmed to 1900 chars for Discord limits.

## FAQ

**Do members need to mention the bot?** No. Any message in an allowed channel is a question with its own thread.

**Why "Please wait"?** Cooldown still running or daily tier limit reached. Reply says which.

**Why does a file question cost more?** Attachment and very long questions count 3, they cost more allowance.

**Stop in a hurry?** Owner posts `!bridge kill`, revive with `!bridge revive`.

**Who uses it most?** Owner posts `!bridge report`.

**Stub replies only?** Real Muse not wired yet. Implement `ask()` in `src/bridge/adapter.py`.

**Bot sees empty messages?** Turn on MESSAGE CONTENT INTENT, restart.

**Change limits?** Cooldown via `COOLDOWN_SECONDS`, daily tiers in `src/bridge/config.py`.

## Roadmap and changelog

- [ROADMAP.md](ROADMAP.md)
- [CHANGELOG.md](CHANGELOG.md)
- Planning: [.planning/PROJECT.md](.planning/PROJECT.md), [.planning/REQUIREMENTS.md](.planning/REQUIREMENTS.md), [.planning/ROADMAP.md](.planning/ROADMAP.md), [.planning/STATE.md](.planning/STATE.md), [codebase map](.planning/codebase/ARCHITECTURE.md)

## License

No license file included yet. Until one is added, all rights reserved by the owner; ask before reusing this code.

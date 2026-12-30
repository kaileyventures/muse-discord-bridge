<p align="center">
  <img src="./banner-v3.svg" alt="discord-muse-bridge banner" width="100%" />
</p>

# muse-discord-bridge

Chat with your Muse personal agent from Discord, with limits that keep server use fair. Server members can ask questions and get answers in their own thread, while a cooldown and daily limits stop anyone from burning the owner's Muse allowance.

## What it is

muse-discord-bridge is a small, modular Python bot that connects a Discord server to your Muse agent. A member posts a question in an allowed channel, the bridge checks the filter and the member's limits first, opens a thread for that conversation, queues the question, passes it to Muse through a clean adapter interface, and posts the reply back in the thread. Follow-ups posted inside that thread stay in the same thread - no new thread per message. A new question in the main channel starts a new thread.

The owner keeps full control: no cooldown, no daily limit, only the owner can stop or revive the bridge, override one member's daily limit, and pull the daily and weekly usage reports. Big actions still wait for owner approval inside Muse; Discord users cannot approve them.

## Features

| Feature | What it does |
| --- | --- |
| Thread per conversation | A question in the main channel opens one thread; follow-ups inside that thread are answered there, no new thread per message. Only the member who started the thread can ask in it |
| Attachments in | Files and photos sent with a question are passed to Muse as attachment URLs; replies are text |
| 1 minute cooldown per user | 60 seconds between questions (follow-ups in your thread count too), bot DMs the seconds left |
| Daily limits by role | New member 5, regular 20, mod 100 weighted questions, reset at UTC midnight |
| Owner exempt | No cooldown, no daily limit |
| Question weighting | Short counts 1; long (over 800 chars) or 1-2 files counts 2; very long (over 2000 chars), 3+ files, or long with a file counts 3 (cap) |
| One-by-one queue | Questions answered in order, max 50 waiting (3 per member, 10 for the owner), no pile-up |
| Spam and blocked-words filter | Blocked words (also in filenames), 3+ links, Discord invites, @everyone/@here, 6+ mentions and repeated-character spam refused before Muse |
| Daily usage report | Owner sees weighted usage per member (owner's own use is not counted) |
| Owner limit override | Owner sets one member's daily limit with `!bridge limit @user N`, or removes it with `reset`; beats the role tier, `0` blocks, confirmation comes by DM |
| Weekly usage chart | Owner gets a 7-day text bar chart of weighted questions with `!bridge weekly` |
| Kill switch | Owner stops and revives the bridge; queued questions are refunded and a running reply is dropped |
| Allowlisted channels only | Bot ignores every other channel |
| Token from environment only | Never in code |
| Whole-server cap | 500 weighted questions per day across the server, protects the owner limit |
| Attachment cap | Max 5 files, 10 MB each, PNG/JPG/GIF/WebP, TXT/LOG/MD/CSV, PDF and JSON only, extension must match the type |
| Ping-safe replies | Answers cannot ping @everyone or roles |
| Fail-closed channels | Only listed channels work, bot will not start without an owner ID and channel list |

## How to use

### Asking a question

1. Go to a channel where the bridge is allowed to work.
2. Post your question as a normal message. You can attach files or photos. Mentioning the bot is not required.
3. The bridge opens a thread named after you and posts the answer there.
4. Ask follow-ups inside that same thread. Each follow-up is answered in that thread - the bot does not open a new thread for every message. Only you can ask in your thread; another member posting there is refused. Asking again in the main channel starts a fresh thread. Editing a message does not send a new question.

If you ask again too soon, the bot DMs you how many cooldown seconds are left. If you hit your daily limit, it DMs you your limit. Notices come by DM (at most one a minute), so allow DMs from server members or you will not see them.

### Commands

Commands work in an allowed channel or its threads, not in DM, and must be typed exactly as shown. Members typing them are ignored.

| Command | Who | What it does |
| --- | --- | --- |
| `!bridge report` | Owner only | Today's usage sent to owner DM: weighted questions per user and total |
| `!bridge weekly` | Owner only | Last 7 days as a text bar chart, sent to owner DM |
| `!bridge limit @user N` | Owner only | Sets that member's daily limit to N weighted questions, whatever their role tier; `0` blocks them; confirmation by DM |
| `!bridge limit @user reset` | Owner only | Removes the override, member goes back to their role tier limit |
| `!bridge kill` | Owner only | Stops the bridge, queued questions refunded, new questions get a stopped reply |
| `!bridge revive` | Owner only | Starts the bridge again after a kill |

## How to install

### 1. Create the Discord bot

1. Open the [Discord Developer Portal](https://discord.com/developers/applications), choose **New Application**, name it e.g. `Muse`.
2. Open **Bot** in the left sidebar, choose **Reset Token**, copy the token. Keep it private: environment variable only, never code, chat, or screenshot.
3. Turn **Public Bot** off, so only you can add it to a server.
4. Leave **Require OAuth2 Code Grant** off.
5. Under **Privileged Gateway Intents**, turn **MESSAGE CONTENT INTENT** on. Without it the bot sees empty messages. Presence intent is not needed. Turn **SERVER MEMBERS INTENT** on too if you set `MOD_ROLE_IDS` or `NEW_ROLE_IDS` (role tiers need it).
6. Optionally set avatar/description. `assets/muse-icon.svg` works well as avatar.

### 2. Invite the bot

1. Developer Portal, **OAuth2**, then **URL Generator**.
2. Tick the `bot` scope only.
3. Tick only these permissions: View Channel, Send Messages, Read Message History, Create Public Threads, Send Messages in Threads. Add Create Private Threads only if you set `PRIVATE_THREADS=1`. Nothing else is needed.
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

Only dependency is `discord.py==2.7.1` (pinned, tested version). Missing token exits with a clear message.

### 6. Wire the Muse adapter

Out of the box the bridge answers with a stub reply, so you can test Discord, limits, and queue first. For real answers, subclass `MuseAdapter` in `src/bridge/adapter.py` and implement `ask(text, attachments, user_id, thread_id, is_owner)` returning reply text. Member questions (`is_owner=False`) are untrusted prompt-injection input: run them in a separate tool-less, memory-less session with no access to the owner's files, memory or actions. Never auto-approve actions from Discord. Discord side never talks to Muse directly. See [SETUP.md](SETUP.md).

## Configuration

| Variable | Required | Default | Meaning |
| --- | --- | --- | --- |
| `DISCORD_BOT_TOKEN` | Yes | none | Bot token from Developer Portal |
| `OWNER_ID` | Yes | `0` | Your Discord user ID, exempt, owner commands |
| `ALLOWED_CHANNELS` | Yes | empty = bot refuses to start | Comma-separated channel IDs, fail-closed |
| `COOLDOWN_SECONDS` | No | `60` | Seconds between questions per user |
| `BLOCKED_WORDS` | No | empty | Comma-separated refused words |
| `MOD_ROLE_IDS` | No | empty | Mod role IDs, beat role names so a self-made 'mod' role gets nothing |
| `NEW_ROLE_IDS` | No | empty | New member role IDs |
| `DAILY_LIMIT_NEW` / `REGULAR` / `MOD` | No | 5 / 20 / 100 | Weighted daily limit per tier |
| `GLOBAL_DAILY_LIMIT` | No | 500 | Whole-server weighted cap per day, 0 disables |
| `LIMITS_FILE` | No | empty | Optional JSON file so daily limits, limit overrides, weekly history and thread owners survive a restart |
| `PRIVATE_THREADS` | No | off | `1` for private threads; default public threads are readable by the whole server |

Role tiers match the configured role IDs when set, otherwise Discord role name, case-insensitive:

| Tier | Role names | Daily limit |
| --- | --- | --- |
| New member | `new`, `new member` | 5 |
| Regular | everyone else | 20 |
| Mod | `mod`, `moderator`, `admin` | 100 |
| Owner | your `OWNER_ID` | unlimited, no cooldown |

## Limits explained

| Rule | Value | Notes |
| --- | --- | --- |
| Cooldown | 60 seconds per user | Owner exempt, DM shows seconds left; thread follow-ups count too |
| Daily, new member | 5 weighted | Resets at UTC midnight |
| Daily, regular | 20 weighted | Resets at UTC midnight |
| Daily, mod | 100 weighted | Resets at UTC midnight |
| Short question | counts 1 | Up to 800 chars, no file |
| Long question | counts 2 | Over 800 chars, no file |
| Very long / 3+ files / long + file | counts 3 | Over 2000 chars, or 3+ files, or over 800 chars with a file; cap 3 |
| 1 file | counts 2 | Short question with 1-2 files |
| Whole server | 500 weighted/day | `GLOBAL_DAILY_LIMIT`, protects the owner limit |
| Owner override | per member | `!bridge limit @user N` beats the tier until `reset`; saved with `LIMITS_FILE` |
| Waiting queue | max 3 per member, 10 owner, 50 total waiting | Extra questions refused before a thread opens, and not counted |
| Attachments | max 5, 10 MB each | PNG/JPG/GIF/WebP, TXT/LOG/MD/CSV, PDF, JSON; extension must match type |

Only questions passing filter and limit check are counted. Blocked or over-limit messages use no allowance.

## Architecture

How a question travels, step by step:

```mermaid
flowchart TD
    subgraph DISCORD["Discord server"]
        MEMBER["1. Member asks a question"]
        OWNER["Owner - no limits"]
        CHANNEL["Allowed channel only<br/>fail-closed: unlisted channels ignored"]
        THREAD["Member thread<br/>one thread per conversation<br/>follow-ups stay in it"]
        MEMBER --> CHANNEL
    end

    subgraph BRIDGE["Bridge - the gatekeeper"]
        FILTER{"2. Spam and blocked<br/>words check"}
        LIMITS{"3. Cooldown and daily limit<br/>1 minute cooldown<br/>new 5/day, regular 20/day, mod 100/day"}
        WEIGHT["Question weight<br/>short 1, long or file 2-3"]
        QUEUE["4. Queue, max 50<br/>one question at a time<br/>fair for everyone"]
        REPORT["Daily usage report<br/>who asked, how many"]
        KILL["Kill switch<br/>stop or revive the bridge"]
        REFUSE["Polite reply<br/>please wait, or refused"]
        FILTER -->|Clean| WEIGHT --> LIMITS
        FILTER -->|Spam| REFUSE
        LIMITS -->|Over limit| REFUSE
        LIMITS -->|Allowed| QUEUE
    end

    subgraph MUSE["Muse agent"]
        ADAPTER["5. Adapter<br/>passes question and files"]
        AGENT["Muse prepares the answer<br/>members: tool-less, memory-less"]
        REPLY["6. Answer ready<br/>long answers sent in parts"]
        ADAPTER --> AGENT --> REPLY
    end

    CHANNEL --> FILTER
    QUEUE --> THREAD
    THREAD --> ADAPTER
    REPLY --> THREAD
    OWNER -->|report command| REPORT
    OWNER -->|kill / revive command| KILL
    KILL -.->|pauses| QUEUE
    REPORT -.->|sent to owner| OWNER
    REFUSE -.->|DM to member| MEMBER

    classDef discord fill:#5865F2,color:#fff,stroke:#4752C4
    classDef bridge fill:#161B22,color:#E6EDF3,stroke:#5865F2
    classDef muse fill:#0064E0,color:#fff,stroke:#0040DC
    classDef decision fill:#1F2937,color:#F0F6FC,stroke:#F59E0B
    class MEMBER,OWNER,CHANNEL,THREAD discord
    class WEIGHT,QUEUE,REPORT,KILL,REFUSE bridge
    class ADAPTER,AGENT,REPLY muse
    class FILTER,LIMITS decision
```

**Legend - how to read this diagram**

- **Purple boxes** are people and places inside Discord. Members ask in one allowed channel, and each main-channel question opens its own thread and follow-ups stay in that thread, so answers never mix up and no new thread opens per message. Channel access is fail-closed: only listed channels work, and the bot will not start without an owner ID and channel list.
- **Dark boxes** are the bridge itself, the gatekeeper. It checks spam first, then the member limit: 1 minute cooldown and a daily cap by role (new member 5, regular 20, mod 100). Long questions or file questions count as 2-3, so heavy use cannot slip through as one cheap question.
- **Yellow diamonds** are decisions. Spam or over-limit questions stop here with a polite please-wait or refusal reply, and never reach Muse, so nobody can burn the owner's limit.
- **Blue boxes** are Muse. Allowed questions wait in a one-by-one queue (maximum 50 waiting), pass through the adapter with any attached files, Muse prepares the answer, and the reply is posted back in the member's thread.
- **Owner commands** are separate: the owner has no cooldown or daily limit, can pull the daily usage report (who asked, how many questions), and can stop or revive the whole bridge with the kill switch. Members cannot use these commands.
- **Dotted lines** are side flows: reports go to the owner, refusals go back to the member, and the kill switch pauses the queue.

In plain words: a member asks, the bridge makes sure the question is fair and not spam, then Muse answers inside that member's own thread. If a member asks too often, they simply get a polite "please wait" instead of an answer.

**Current state:** security audit done in [SECURITY.md](.planning/SECURITY.md), tests **57/57 passing**, next step is the [live setup phase plan](.planning/phases/02-live-setup/PLAN.md).

| Module | Job |
| --- | --- |
| `src/bridge/bot.py` | Discord client, threads, commands, wiring |
| `src/bridge/config.py` | Environment configuration, fail-closed channel list |
| `src/bridge/limits.py` | Cooldown, daily limits, tiers, weighting, owner overrides, 7-day history |
| `src/bridge/filter.py` | Blocked words and spam checks |
| `src/bridge/queue_manager.py` | One-by-one queue (max 50), kill switch state |
| `src/bridge/report.py` | Daily report and weekly chart text |
| `src/bridge/adapter.py` | Muse adapter interface and stub |

## Project structure

```text
muse-discord-bridge/
├── banner-v3.svg              <- README banner
├── README.md                  <- this file
├── SETUP.md                   <- short setup checklist
├── ROADMAP.md                 <- phases, planning links
├── CHANGELOG.md               <- Added / Fixed / Improved
├── LICENSE                    <- MIT licence
├── main.py                    <- entry point
├── requirements.txt           <- discord.py==2.7.1 (pinned)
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
│   ├── test_limits.py
│   ├── test_queue_filter_report.py
│   ├── test_audit_fixes.py
│   ├── test_deep_audit.py
│   ├── test_security_audit.py
│   ├── test_final_audit.py
│   ├── test_phase3.py
│   └── test_reaudit.py
└── .planning/
    ├── PLAN.md
    ├── PROJECT.md
    ├── REQUIREMENTS.md
    ├── ROADMAP.md
    ├── STATE.md
    ├── SECURITY.md
    ├── phases/
    │   └── 02-live-setup/
    │       └── PLAN.md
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
- Set `ALLOWED_CHANNELS`; access is fail-closed, so empty or unlisted channels are ignored and the bot will not start without `OWNER_ID` and a channel list. See [SECURITY.md](.planning/SECURITY.md).
- Owner commands only work for `OWNER_ID`.
- Adapter is the only path to Muse. Member questions carry `is_owner=False` and must run tool-less and memory-less; big actions wait for owner approval in Muse, Discord can never approve them.
- Threads are public by default, so the whole server can read questions and answers. Set `PRIVATE_THREADS=1` for private threads (the asker can invite others into their own private thread). Only the member who started a thread can ask follow-ups in it; after a restart without `LIMITS_FILE`, old threads are refused and members start a new one.
- Notices (cooldown, limit, filter) go by DM, so members should allow DMs from server members to see them.
- Replies cannot ping anyone and link embeds are suppressed.
- Long replies are sent in parts under Discord's limit, capped in total length, and cannot ping @everyone or roles.
- Mod and new tiers can be locked to role IDs (`MOD_ROLE_IDS`, `NEW_ROLE_IDS`), a whole-server daily cap protects the owner limit, and attachments are capped by count, size and type.

## FAQ

| Question | Answer |
| --- | --- |
| Do I need to tag the bot? | No. Just write your question in the allowed channel. The bot opens a thread and answers there. |
| Why does it say "Please wait"? | You asked too soon, or today's limit is over. The bot's DM tells you which one and how long to wait. No DM? Allow DMs from server members; notices are sent at most once a minute. |
| Why does a file question count more? | A normal question counts 1. A question with 1-2 files, or a long question, counts 2. A very long question, 3+ files, or a long question with a file counts 3. |
| How do I stop it fast? | Owner only: type `!bridge kill` to stop. Type `!bridge revive` to start it again. |
| Who used it the most today? | Owner only: type `!bridge report`. The report comes to your DM. |
| How was this week? | Owner only: type `!bridge weekly`. You get a simple chart of the last 7 days in your DM. |
| Can I give one member more or less limit? | Yes, owner only: `!bridge limit @user 50` sets that member's daily limit. Use `0` to block them. Use `!bridge limit @user reset` to go back to normal. |
| Why are replies fake / stub? | Real Muse is not connected yet. Connect it in `src/bridge/adapter.py` by writing the `ask()` part. |
| Why does the bot see empty messages? | Turn on MESSAGE CONTENT INTENT in the Discord Developer Portal, then restart the bot. |
| How do I change the limits for everyone? | Change `COOLDOWN_SECONDS` for the wait time, and `DAILY_LIMIT_NEW` / `REGULAR` / `MOD` for daily limits, then restart. |
| Can everyone read my question? | Yes, threads are public by default. Set `PRIVATE_THREADS=1` if you want private threads. |
| Will every reply open a new thread? | No. Ask in the main channel and one thread opens. Follow-ups inside that thread are answered in the same thread. A new main-channel question starts a new thread. Only the member who started a thread can ask in it. |

## Roadmap and changelog

- [ROADMAP.md](ROADMAP.md)
- [CHANGELOG.md](CHANGELOG.md)
- Planning: [.planning/PROJECT.md](.planning/PROJECT.md), [.planning/REQUIREMENTS.md](.planning/REQUIREMENTS.md), [.planning/ROADMAP.md](.planning/ROADMAP.md), [.planning/STATE.md](.planning/STATE.md), [codebase map](.planning/codebase/ARCHITECTURE.md)

## License

MIT - see [LICENSE](LICENSE).

---

<p align="center">Developed by <a href="https://yallahhabibi.is-a.dev/">Yallah Habibi</a></p>

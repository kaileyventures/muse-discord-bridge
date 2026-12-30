# Phase 2 Plan: Live Setup

Goal: the bridge runs live in the owner's Discord server, answering in threads, with limits protecting the owner's Muse limit.

## Steps

1. Create the Discord app
   - Discord Developer Portal, New Application, name it muse-discord-bridge.
   - Bot tab: add bot, Public Bot off, enable MESSAGE CONTENT INTENT.
   - Reset token once, keep it only for the environment step below. Never paste it in chat or code.
2. Invite the bot
   - OAuth2 URL Generator: scope bot, permissions view channel, send messages, create public threads, send messages in threads, read message history.
   - Open the URL, pick the owner's server, authorize.
3. Pick channels and roles
   - Choose one channel for questions, copy its ID with Developer Mode on.
   - Copy the owner user ID the same way.
   - Make sure new, regular, mod role names match the tiers, or accept regular for everyone.
4. Set environment
   - DISCORD_BOT_TOKEN, OWNER_ID, ALLOWED_CHANNELS, COOLDOWN_SECONDS=60, BLOCKED_WORDS as needed.
   - Local test: pip install -r requirements.txt, then python3 main.py.
   - Startup must fail if token, owner, or channels are missing. That is the fail-closed check working.
5. Wire the real Muse adapter
   - Replace StubAdapter in src/bridge/adapter.py with the real Muse connection.
   - Check attachment type and size before downloading anything.
   - No auto-approval: big actions wait for the owner in Muse.
6. Smoke test in the server
   - Owner asks a question: thread opens, answer arrives.
   - Member asks twice fast: second gets the cooldown reply.
   - Member in a non-allowed channel: bot stays silent.
   - Owner runs !bridge report, !bridge kill, !bridge revive. Member trying them gets nothing.
7. Host it 24/7
   - Free host with secret environment variables, auto-restart on crash.
   - Remember limits reset on restart until storage is added.
8. Announce
   - Pin a short post in the channel: how to ask, 1 minute cooldown, daily limits by role.

## Done when

- A member question gets a real Muse answer in its own thread.
- Cooldown, daily limit, kill switch, and report all verified live.
- Token exists only in host secrets, nowhere in the repo.

# Setup

1. Create a Discord bot in the Developer Portal, keep **Public Bot** off,
   enable Message Content Intent (and Server Members Intent if you set
   role IDs), invite it with only: View Channel, Send Messages, Read
   Message History, Create Public Threads, Send Messages in Threads
   (plus Create Private Threads if PRIVATE_THREADS=1).
2. Copy `.env.example` values into your environment. Token goes in
   `DISCORD_BOT_TOKEN` environment variable only, never in code or chat.
3. Set `OWNER_ID` to your Discord user ID and `ALLOWED_CHANNELS` to the
   channel IDs where the bot may work. Both are required: access is
   fail-closed and the bot will not start without them.
4. Optional safety settings: `MOD_ROLE_IDS` and `NEW_ROLE_IDS` (role IDs
   beat role names), `DAILY_LIMIT_NEW` / `REGULAR` / `MOD`,
   `GLOBAL_DAILY_LIMIT` whole-server cap, `LIMITS_FILE` so daily limits
   survive a restart, `BLOCKED_WORDS`, `COOLDOWN_SECONDS`, `PRIVATE_THREADS=1` for private
   threads (default public: whole server can read them). Setting a
   limit or cooldown to 0 disables it and logs a startup warning.
5. Install: `pip install -r requirements.txt`
6. Run: `python3 main.py`
7. Wire a real Muse adapter in `src/bridge/adapter.py` replacing the stub.
   Member questions (`is_owner=False`) must run tool-less and memory-less;
   never auto-approve actions from Discord.

Full guide: [README.md](README.md). Live setup plan:
[.planning/phases/02-live-setup/PLAN.md](.planning/phases/02-live-setup/PLAN.md).
Licence: MIT, see [LICENSE](LICENSE).

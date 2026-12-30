# Setup

1. Create a Discord bot in the Developer Portal, enable Message Content
   Intent, invite it to your server with thread and message permissions.
2. Copy `.env.example` values into your environment. Token goes in
   `DISCORD_BOT_TOKEN` environment variable only, never in code or chat.
3. Set `OWNER_ID` to your Discord user ID and `ALLOWED_CHANNELS` to the
   channel IDs where the bot may work.
4. Install: `pip install -r requirements.txt`
5. Run: `python3 main.py`
6. Wire a real Muse adapter in `src/bridge/adapter.py` replacing the stub.

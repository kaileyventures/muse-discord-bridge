# Security Audit

Date: 2026-12-30. Scope: token handling, permissions, abuse limits.

## Findings

| Area | Finding | Status |
|---|---|---|
| Token | Read only from DISCORD_BOT_TOKEN environment variable, never in code, .env gitignored, startup fails without it | OK |
| Owner commands | kill, revive, report check author id equals OWNER_ID | OK |
| Owner unset | OWNER_ID default 0 matched nobody, but bot still ran | Fixed: startup now requires OWNER_ID |
| Channels | Empty ALLOWED_CHANNELS meant every channel was allowed | Fixed: fail closed, only listed channels, startup requires the list |
| Abuse limits | 60s cooldown, daily tiers new 5 / regular 20 / mod 100, weight up to 3 for long or file questions, owner exempt | OK |
| Queue | Unbounded queue could pile up under spam | Fixed: max 50 waiting jobs |
| Filter | Blocked words and spam check run before limits are recorded | OK |
| Empty messages | Empty text could create a thread | Fixed: ignored when no text and no attachment |
| Bot messages | Other bots ignored, no reply loops | OK |
| Reply size | Replies capped at 1900 characters | OK |

## Remaining risks

- Blocked-word match is substring based, so a blocked word inside a longer word also blocks. Keep the list short and specific.
- Limits are in memory. Restarting the bot resets cooldown and daily counts.
- Attachment URLs are passed to the adapter. The real adapter must check file type and size before downloading.
- Role names decide tiers. Anyone who can rename roles or grant mod roles can raise limits, so keep role management owner-only in Discord.
- The stub adapter must be replaced carefully. Never auto-approve actions coming from Discord.

## Rules for live setup

- Token only in environment or host secret variables, never in chat, code, or commits.
- Public Bot off in the Developer Portal, invite only to the owner's server.
- Least permissions on invite: view channel, send messages, create public threads, send in threads, read message history.

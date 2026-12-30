# Security Audit

Date: 2026-12-30. Scope: token handling, permissions, abuse limits,
prompt-injection boundary, thread privacy. Full 24-finding audit and
fix list: `~/workspace/security-audit.md` (owner copy). All 24 fixed
2026-12-30, regression tests in `tests/test_security_audit.py`
(44 tests total after the final audit, all passing, discord.py 2.7.1 pinned and tested).

## Fixed in the 24-finding audit

| # | Finding | Fix |
|---|---|---|
| 1 | Prompt injection: member question reached the adapter with no trust boundary | `is_owner` flag on every adapter call; adapter contract requires a tool-less, memory-less session for members, no auto-approval from Discord |
| 2 | Empty-thread spam when queue full, refund cleared cooldown | Queue space checked before recording or creating a thread; submit failure deletes the new thread; refunds keep the cooldown |
| 3 | Thread hijack after restart or eviction | Only the thread starter may ask follow-ups; thread owners persist beside the limits file; unknown threads are refused |
| 4 | Edit-after-check bypass | Job snapshots checked text and attachment URLs at submit time |
| 5 | Public thread privacy | Optional `PRIVATE_THREADS=1`; public default documented in README/SETUP |
| 6 | New alt accounts defaulted to regular 20/day | With `NEW_ROLE_IDS` set, role-less members get the new tier |
| 7 | Kill switch did not stop the running job | Reply re-checks enabled before posting; killed reply is dropped and refunded |
| 8 | Failed answers still cost the user | Adapter error, timeout and empty reply refund the weight |
| 9 | Attachment type bypass | Missing type/size/filename refused; extension must match the claimed type |
| 10 | Reply link/embed injection | `suppress_embeds=True` on every bot send |
| 11 | Filter evasion (leet, homoglyph, invites, filenames) | Leet/homoglyph folding for blocked words, Discord invite links refused, attachment filenames checked |
| 12 | One slow job blocked the queue 180s | Adapter timeout 60s |
| 13 | Unbounded limits memory, file rewrite churn | Check creates no entry; zero entries and stale cooldowns pruned on save |
| 14 | Limits file failed open, weak permissions | Corrupt file logs a warning; atomic tempfile write with 0o600 |
| 15 | No logging or audit trail | stdlib logging for blocked/killed/dropped/failed events, IDs only, never message text or token |
| 16 | Invite permissions wider than needed | README/SETUP list only the five permissions the code needs |
| 17 | discord.py unpinned | Pinned to tested `discord.py==2.7.1` |
| 18 | bot.py had no runtime tests | Fake-Discord runtime tests for on_message paths; real discord.py construction verified |
| 19 | This file was outdated | Refreshed to match current code |
| 20 | Config 0 silently disabled protections | Startup warning for global cap, cooldown or tier limit set to 0 |
| 21 | Owner could flood the queue | Owner per-user queue cap 10 |
| 22 | Public notices leaked limit/filter state | Notices go by DM only |
| 23 | Display-name bidi/markdown spoofing | Thread names stripped of bidi, control and markdown characters |
| 24 | Members intent off, tier misclassification | Members intent enabled when role IDs are configured; portal toggle documented |

Earlier fixes still in place: fail-closed channels and owner ID,
whole-word blocked matching with separator-evasion catch, role-ID
tiers beating role names, queue max 50 and per-user caps, kill
refunds queued jobs, whole-server daily cap, ping-safe replies,
report by owner DM, token from environment only.

## Final audit fixes (after the 24)

Private threads were actually public (discord.py ignores the type when
a message is passed) - now created without a message and the asker is
added. Concurrent messages could race past the queue cap and spam
threads - a slot is now reserved before any await. Send failures
refund, future cooldown timestamps cannot lock a user out, cooldown
survives midnight, text/html attachments and bare discord.gg invites
are refused, a PRIVATE_THREADS typo fails startup, blocked-word work
is capped and cached, and exception text is never logged.

## Remaining risks (accepted, documented)

- A real adapter is still the owner's responsibility: if it gives
  member sessions tools, files or memory, prompt injection (#1) is
  back. The contract in `src/bridge/adapter.py` must be honoured.
- Attachment content is not inspected: a renamed executable with a
  `.png` name and image type passes the bridge. The adapter must
  re-check type/size before downloading and never execute files.
- Homoglyph folding covers common Cyrillic lookalikes, not every
  Unicode confusable. Blocked-word filtering is a speed bump, not a
  guarantee.
- Public threads remain the default; set `PRIVATE_THREADS=1` if
  questions may be personal. Notices need members to allow DMs.
- One bot instance assumed; the limits file has no multi-process
  locking. Local host attackers are out of scope.

## Rules for live setup

- Token only in environment or host secret variables, never in chat, code, or commits.
- Public Bot off in the Developer Portal, invite only to the owner's server.
- Least permissions on invite: view channel, send messages, create public threads, send in threads, read message history (create private threads only if PRIVATE_THREADS=1).
- Enable Message Content Intent; enable Server Members Intent if role IDs are set.

# Changelog

## Added
- Phase 3: owner limit override command `!bridge limit @user N` and `!bridge limit @user reset`, beats the role tier, 0 blocks, saved in the limits file
- Phase 3: weekly usage chart `!bridge weekly`, 7 days of weighted totals tracked in the limits file, text bar chart sent to owner DM (50 tests total, all passing)
- MIT licence (LICENSE file) and licence notes in README, ROADMAP and SETUP
- Docs refreshed after the deep audit: .env.example covers every setting with comments, .gitignore covers the limits file, ROADMAP and SETUP match the current state
- Security audit in .planning/SECURITY.md, fail-closed channel and owner checks, bounded queue
- More tests: queue order and kill switch, filter, report, weight edges (9 total, all passing)
- Phase 2 live setup plan in .planning/phases/02-live-setup/PLAN.md
- New SVG banner (Discord to Muse), old banner images removed
- Fully detailed README: install steps, usage, configuration, limits table, architecture diagram, project tree, security notes, FAQ
- GSD markdown map: project, requirements, roadmap phases, state, codebase docs
- Discord bridge bot with thread per conversation
- Cooldown, role daily limits, question weighting, queue
- Blocked words filter, daily report, kill switch
- Banner, README, setup guide

## Fixed
- Re-audit: attachment size/type checks are exact (negative or boolean size and fake types like image/evil no longer pass, extension must match); a full queue no longer leaks per-user slots and racing thread creations count against the 50 cap before a thread opens; `!bridge limit` needs exactly one mention, a giant fake ID cannot crash it, and its confirmation goes to owner DM instead of the public channel; `!bridgefoo` is a normal question, not a swallowed command; kill stops a long reply between parts; one bad entry in the limits file no longer wipes everyone's limits (57 tests total, all passing)
- README matches reality: thread follow-ups stay in the same thread (no new thread per message), only the thread starter can ask in it, weighting and UTC-midnight reset spelled out, DM notice limits noted
- Final audit: PRIVATE_THREADS really creates a private thread now (passing the message made discord.py create a public one) and adds the asker; concurrent messages cannot race past the per-user queue cap or spam threads; a reply that fails to send is refunded and an unarchive failure no longer blocks it; non-text adapter replies are refused instead of leaking their repr
- Final audit: future cooldown timestamps cannot lock a user out, cooldown no longer resets at midnight, text/html attachments renamed .txt are refused, bare discord.gg invites are spam, a PRIVATE_THREADS typo fails startup instead of falling back to public, blocked words are capped and patterns cached, exception text (which can carry URLs or secrets) is never logged, owner asking in an unknown thread no longer claims it, notices stay bounded under distinct-user floods (44 tests total, all passing)
- Security audit (24 findings) fixed: member questions carry an is_owner flag and the adapter contract requires a tool-less, memory-less session for members; queue space is checked before any thread is created and refunds keep the cooldown, so empty-thread spam is closed; only the member who started a thread can ask in it, thread owners persist with the limits file, unknown threads are refused
- Queued jobs snapshot the checked text and attachments, so editing a message cannot bypass the filter or weight; kill switch drops a running reply and refunds it; adapter errors, timeouts and empty replies refund the limit; adapter timeout lowered to 60s
- Attachments with missing type, size or filename are refused and the extension must match the type; blocked words catch leet and homoglyph evasion, Discord invite links and blocked filenames are refused; replies suppress link embeds; thread names are stripped of bidi and markdown spoofing
- Optional private threads (PRIVATE_THREADS), role-less members get the new tier when NEW_ROLE_IDS is set, owner queue cap 10, notices go by DM instead of the public channel, members intent enabled when role tiers are configured
- Limits check no longer creates entries, zero entries are pruned, limits file is written atomically with owner-only permissions and a corrupt file logs a warning instead of silently resetting; logging added for blocked, killed, dropped and failed events (IDs only, never message text); config warns at startup when a limit or cooldown is set to 0
- Invite permissions trimmed to the five the code needs, discord.py pinned to the tested 2.7.1, bot runtime paths covered by fake-Discord tests (37 total, all passing)
- Deep audit fixes: mod tier by role ID so a self-made 'mod' role cannot buy mod limits, blocked words match whole words (no 'class' false positive) yet catch separator evasion, link spam counts real links, @everyone and mention spam refused
- Kill switch now refunds and notifies every waiting question instead of dropping it silently, stopped or full queue refuses without eating the limit, max 3 waiting questions per user
- Attachments capped at 5 files, 10 MB each, images/text/PDF/JSON only; replies cannot ping @everyone or roles, are capped in length, and a hung adapter times out instead of blocking the queue
- Bot notices throttled per user so blocked or cooldown spam cannot flood the channel, daily report goes to the owner's DM, another member cannot hijack your thread
- Whole-server daily cap, optional limits file so limits survive a restart, UTC day reset, refund after midnight no longer eats today's allowance
- Deep audit regression tests added (26 total, all passing)
- Code audit fixes: worker no longer dies on one bad job, full queue no longer blocks or eats a user's daily limit, thread failure refunds the limit, long replies are sent in parts instead of cut, empty or failed replies get a clear message
- Owner commands are case-insensitive and non-owner or unknown !bridge commands no longer count as questions
- Limits no longer crash when a tier is missing, user 0 is not treated as owner, cooldown never shows 0s left
- Filter is case-insensitive for blocked words and link spam, daily report is capped under Discord's message limit
- Bad numeric environment values fail with a clear message, token is hidden from config repr, main.py works from any folder
- Audit regression tests added (16 total, all passing)

## Improved
- README project tree and security notes match the deep audit state

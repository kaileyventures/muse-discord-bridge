# Changelog

## Added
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

# Changelog

## Added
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
- Code audit fixes: worker no longer dies on one bad job, full queue no longer blocks or eats a user's daily limit, thread failure refunds the limit, long replies are sent in parts instead of cut, empty or failed replies get a clear message
- Owner commands are case-insensitive and non-owner or unknown !bridge commands no longer count as questions
- Limits no longer crash when a tier is missing, user 0 is not treated as owner, cooldown never shows 0s left
- Filter is case-insensitive for blocked words and link spam, daily report is capped under Discord's message limit
- Bad numeric environment values fail with a clear message, token is hidden from config repr, main.py works from any folder
- Audit regression tests added (16 total, all passing)

## Improved
- Nothing yet

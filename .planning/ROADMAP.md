# Roadmap: muse-discord-bridge

## Overview
Phase 1 built the bridge core with limits and safety. Phase 2 wires the
live Muse adapter. Phase 3 adds owner controls and reporting polish.

## Phases
- [x] **Phase 1: Bridge Core** - bot, limits, queue, filter, report, kill switch
- [ ] **Phase 2: Live Adapter** - real Muse connection, end-to-end test in Discord
- [ ] **Phase 3: Owner Controls** - limit override command, weekly usage chart

## Phase Details

### Phase 1: Bridge Core
**Goal**: Members can ask through Discord threads with abuse controls.
**Requirements**: BRG-01..03, LIM-01..04, SAF-01..04, REP-01
**Success Criteria**: unit tests pass, bot starts with stub adapter.

### Phase 2: Live Adapter
**Goal**: Real answers from owner's Muse in Discord threads.
**Requirements**: BRG-04
**Success Criteria**: owner asks in Discord, real reply arrives in thread.

### Phase 3: Owner Controls
**Goal**: Owner tunes limits and sees weekly usage.
**Requirements**: LIM-05, REP-02
**Success Criteria**: override command works, chart renders from usage data.

Planning detail: [PLAN.md](PLAN.md) - State: [STATE.md](STATE.md)

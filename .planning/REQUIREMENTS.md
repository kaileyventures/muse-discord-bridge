# Requirements

## v1 Requirements

### Bridge
- [x] **BRG-01**: Member mentions bot in allowlisted channel, thread opens
- [x] **BRG-02**: Question reaches Muse through adapter, reply in thread
- [x] **BRG-03**: Attachments pass through both ways
- [ ] **BRG-04**: Live Muse adapter replaces stub

### Limits
- [x] **LIM-01**: 60 second cooldown per user
- [x] **LIM-02**: Daily limits by role: new 5, regular 20, mod 100
- [x] **LIM-03**: Owner exempt from cooldown and limits
- [x] **LIM-04**: Long/file questions weighted 2-3
- [ ] **LIM-05**: Owner can override a user's limit by command

### Safety
- [x] **SAF-01**: Allowlisted channels only
- [x] **SAF-02**: Blocked words and spam filter
- [x] **SAF-03**: Kill switch and revive, owner only
- [x] **SAF-04**: Bot token from environment only

### Reporting
- [x] **REP-01**: Daily usage report command
- [ ] **REP-02**: Weekly usage chart

## Traceability
| Requirement | Phase | Status |
|---|---|---|
| BRG-01..03, LIM-01..04, SAF-01..04, REP-01 | Phase 1 | Complete |
| BRG-04 | Phase 2 | Pending |
| LIM-05, REP-02 | Phase 3 | Pending |

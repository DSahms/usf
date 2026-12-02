# Build State Ledger

Authoritative record of slices. If this file and `git log` disagree, STOP — drift.

| Slice | Name | Status | Tag | Acceptance | Open questions |
|---|---|---|---|---|---|
| 0 | Repo skeleton, CI, protected-path guard | accepted | v0.1 | 16/16 | none |
| 01 | Settings, secrets, logging, CLI, correlation ID | accepted | v0.2 | 49/49 | none |
| 02 | SQLAlchemy, Alembic, projects table | accepted | v0.3 | 5/5 | none |
| 03 | Events (partitioned), outbox, idempotency | accepted | v0.4 | 8/8 | none |
| 04 | Domain FSM: phases, transitions, guards | not dispatched | — | — | — |

Statuses: not dispatched · dispatched · in review · accepted · rejected · reverted.

## Seed log
- 2026-12-01: v0.0 seed sealed
- 2026-12-01: v0.1 = slice 0 accepted + slice-1 seed
- 2026-12-01: v0.2 = slice 1 accepted (49/49)
- 2026-12-01: v0.3 = slice 2 accepted (5/5) + slice-3 seed
- 2026-12-02: v0.4 = slice 3 accepted (8/8) + slice-4 seed
# Build State Ledger

Authoritative record of slices. If this file and `git log` disagree, STOP — drift.

| Slice | Name | Status | Tag | Acceptance | Open questions |
|---|---|---|---|---|---|
| 0 | Repo skeleton, CI, protected-path guard | accepted | v0.1 | 16/16 | none |
| 01 | Settings, secrets, logging, CLI, correlation ID | accepted | v0.2 | 49/49 | none |
| 02 | SQLAlchemy, Alembic, projects table | accepted | v0.3 | 5/5 | none |
| 03 | Events (partitioned), outbox, idempotency | accepted | v0.4 | 8/8 | none |
| 04 | Domain FSM: phases, transitions, guards | accepted | v0.5 | 25/25 | none |
| 05 | WorkflowEngine protocol + PG reference impl | accepted | v0.6 | 9/9 | none |
| 06 | Artifact registry + local CAS | accepted | v0.7 | 7/7 | none |
| 7a | Contract base + schema versioning | accepted | v0.7a | 7/7 | none |
| 7b | Traceability + property tests (Ruling 11) | accepted | v0.7b | 5/5 | none |
| 7.5 | Walking skeleton + INTERFACE FREEZE | not dispatched | — | — | — |

Statuses: not dispatched · dispatched · in review · accepted · rejected · reverted.

## Seed log
- 2026-12-01: v0.0 seed sealed
- 2026-12-01: v0.1 = slice 0 accepted + slice-1 seed
- 2026-12-01: v0.2 = slice 1 accepted (49/49)
- 2026-12-01: v0.3 = slice 2 accepted (5/5) + slice-3 seed
- 2026-12-02: v0.4 = slice 3 accepted (8/8) + slice-4 seed
- 2026-12-02: v0.5 = slice 4 accepted (25/25) + slice-5 seed
- 2026-12-02: v0.6 = slice 5 accepted (9/9) + slice-6 seed
- 2026-12-02: v0.7 = slice 6 accepted (7/7) + slice-7a seed
- 2026-12-02: v0.7a = slice 7a accepted (7/7) + slice-7b seed
- 2026-12-02: v0.7a.1 = Ruling 11 amendment (cross-field rule removed)
- 2026-12-02: v0.7b = slice 7b accepted (5/5) + slice-7.5 seed

## Interface notes
- WorkflowEngine.signal() opens its own session (frozen signature carries no Session). Before 7.5 freeze, evaluate.
- Idempotency caching for workflow signals: replay success only when stored outcome phase matches current phase.
- Contract registry invariants enforced at class definition (ADR 0009).
- TraceableContract fields are semantically independent (Ruling 11).
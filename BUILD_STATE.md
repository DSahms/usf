# Build State Ledger

Authoritative record of slices. If this file and `git log` disagree, STOP ÃƒÂ¢Ã¢â€šÂ¬Ã¢â‚¬Â drift.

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
| 7.5 | Walking skeleton + INTERFACE FREEZE | accepted | v0.8 | 6/6 | none |
| 08 | Analyst cell contract (approver authors) | accepted | v0.9 | 21/21 | none |
| 09 | Agent registry, cell definitions, config versions | accepted | v0.11 | all green | none |
| 10 | Model gateway + cost (10a+10b) | accepted | v0.12 | - | - |
| 11 | Executor (11a+11b+11c) | accepted | v0.13 | all green | none |
| 12 | Bench substitution (auto, admin, off-bench) | pending | - | - | - |

Statuses: not dispatched Ãƒâ€šÃ‚Â· dispatched Ãƒâ€šÃ‚Â· in review Ãƒâ€šÃ‚Â· accepted Ãƒâ€šÃ‚Â· rejected Ãƒâ€šÃ‚Â· reverted.

## INTERFACE FREEZE ACTIVE (v0.8)

The following six interfaces are frozen per ADR 0009. Any change requires:
superseding ADR + version bump + sole approver sign-off. No in-slice edits.

- `WorkflowEngine` ÃƒÂ¢Ã¢â€šÂ¬Ã¢â‚¬Â start, signal, query, cancel, get_history
- `EventWriter` ÃƒÂ¢Ã¢â€šÂ¬Ã¢â‚¬Â write
- `ArtifactStore` ÃƒÂ¢Ã¢â€šÂ¬Ã¢â‚¬Â register, read, read_scoped, approve, get_parents,
  get_children, list_orphans
- `Contract` (base) ÃƒÂ¢Ã¢â€šÂ¬Ã¢â‚¬Â SCHEMA_VERSION, CONTRACT_TYPE, from_previous
- `Executor` (stub) ÃƒÂ¢Ã¢â€šÂ¬Ã¢â‚¬Â execute
- `Settings` ÃƒÂ¢Ã¢â€šÂ¬Ã¢â‚¬Â database_url, usf_actor, log_level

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
- 2026-12-02: v0.7b.2 = Ruling 12 amendment (frozen test corrections)
- 2026-12-02: v0.8 = slice 7.5 accepted (6/6) - INTERFACE FREEZE
- 2026-12-02: v0.8.1 = slice 8 seed (approver-authored analyst contract + accept-08)
- 2026-12-02: v0.9 = slice 8 accepted (21/21)
- 2026-12-02: v0.9.1 = slice 9 seed (accept-09 frozen tests)
- 2026-12-02: v0.10 = slice 9 accepted [VOID, Ruling 17]
- 2026-12-02: v0.10.1 = slice 10 seed (accept-10 frozen tests)
- 2026-12-02: v0.10.2 = ledger correction, clean baseline for slice 9 build
- 2026-12-02: v0.11 = slice 9 accepted (real build, Factory v0.11-draft)
- 2026-12-02: v0.12 = slice 10 accepted; baseline for slice 11
- 2026-12-02: v0.12.1 = slice 11 seed (accept-11a/b/c frozen tests, Ruling 20)
- 2026-12-02: v0.12.2 = slice 11 seed amendment (Ruling 21: helper imports + GatewayError ref)
- 2026-12-02: v0.13 = slice 11 accepted

## Rulings ledger
- Ruling 1/ADR 0018: frozen acceptance tests exempt from lint/mypy/coverage
- Ruling 3: quality-gate scope = `usf scripts tests` only
- Ruling 7: approver runs `make accept-N`, builder runs pytest/ruff/mypy
- Ruling 9: every slice message has PowerShell seed + Factory dispatch
- Ruling 10: local postgres broken on Win11 26300; use Neon remote
- Ruling 11: TraceableContract fields semantically independent
- Ruling 12: accept-07-5 corrected (projects.id, Contract.__annotations__)
- Ruling 13: registry seed files are JSON (stdlib); no YAML dependency in Foundation
- Ruling 14: agents/cells are global config; cross-project denial is tested in slice 15 and executor slices
- Ruling 15: related slices may be batched into one dispatch (10a+10b, 11a-c, 13a-c) under a size cap; approver still runs every gate and makes every tag
- Ruling 16: live LiteLLM adapter reads API keys from env vars directly; usf.secrets wiring deferred to executor slice
- Ruling 17: tag v0.10 was created with no Slice 9 code behind it and is VOID. Clean baseline is v0.10.2. Slice 9 will be accepted as v0.11. Tags are never deleted or reused.
- Ruling 18: the Two-Step Loop workflow is documented in docs/TWO_STEP_LOOP.md and is the standard slice cycle
- Ruling 19: accept-10 test_snapshot_is_immutable_when_prices_change corrected 0.29 -> 0.27 (approver arithmetic error; 10*9/1000 + 20*9/1000). Baseline v0.11.1
- Ruling 20: slice 11a-c spec frozen at v0.12.1. PgExecutor(session, gateway, prices, cas=None) uses the CALLER'S session (flush only, no commit; matches CONVENTIONS). execute(invocation) preserved from the frozen protocol. Invocation/ExecutionResult become concrete frozen dataclasses with the exact fields the original Protocols declared. Migration 0007 adds attempt_history. Validation policy for 11 = exact_match; analyst.v1 deferred to slice 13. Escalation emits events (budget.breached, invocation.failed) but does not drive workflow transitions (the orchestrator in slice 13 does that).
- Ruling 21: accept-11 seed amendment v0.12.1 -> v0.12.2. (a) acceptance/accept-11/conftest.py now inserts its own directory onto sys.path so `from helpers import ...` resolves regardless of pytest import mode. (b) test_slice11b GatewayError references moved from ns.proto to ns.errors -- usf/gateway/protocol.py does not export GatewayError and usf/gateway is read-only. (c) leftover `_read_dump*.txt` files from the read-only dump phase were removed. Factory dispatch unchanged; only the baseline tag moves.

## Interface notes
- `WorkflowEngine.signal()` opens its own session (frozen signature carries no Session param ÃƒÂ¢Ã¢â€šÂ¬Ã¢â‚¬Â accepted for Foundation)
- Idempotency caching: replay only when stored outcome phase matches current phase
- Contract registry invariants enforced at class definition (ADR 0009)
- `LocalCasStore.list_orphans` reports real hashes; `PgArtifactStore.list_orphans` scans shards. No sweep (ADR 0012)
# CONVENTIONS.md

Fixed once. The builder never invents these per slice.

## Time
- All timestamps UTC, ISO-8601 with microseconds, `timestamptz` in DB.
- No local time. No naive datetimes.

## IDs
- UUIDv7 (`uuid6.uuid7()`) for all primary keys.
- Idempotency key hash: SHA-256 hex of `project_id || operation_type || natural_key`.

## Errors
- Base: `USFError(Exception)`. Subclasses per domain: `InvalidTransition`,
  `ContractViolation`, `BudgetExceeded`, `ConcurrencyUnsupported`,
  `ActorUnauthorized`, `UnknownActor`, `ProtectedPathViolation`.
- Every error carries `code` (stable string), `message`, `context` dict.
  Tests assert on `code`, never on `message`.
- No bare `except:`. No `raise Exception`.

## Transactions
- The **caller** opens transactions. Services accept `Session` and never call
  `commit()`/`rollback()`.
- CLI: one transaction per command.
- Executor: one transaction per invocation outcome.

## Naming
- Modules `snake_case`. Packages `usf.<layer>.<feature>`:
  `domain`, `services`, `storage`, `agents`, `cells`, `gateway`, `cli`,
  `contracts`, `telemetry`, `secrets`, `executor`.
- Tables plural `snake_case`: `projects`, `events`, `outbox`, `artifacts`,
  `idempotency_keys`, `actors`, `agents`, `agent_versions`, `cells`,
  `cell_versions`, `workflow_executions`, `cost_records`, `attempt_history`.
- Event types dotted: `project.created`, `artifact.admitted`,
  `workflow.transitioned`, `approval.recorded`, `override.recorded`,
  `budget.breached`, `bench.substituted`.

## Module layout
```
usf/
├── domain/        # phases, FSM, guards — pure, no I/O
├── contracts/     # Pydantic v2, migration helpers
├── services/      # workflow, artifacts, agents, cells, cost, idempotency, events
├── storage/       # SQLAlchemy models, repositories, CAS
├── gateway/       # ModelGateway protocol, LiteLLM adapter, fakes
├── cells/         # cell wiring (analyst, echo)
├── executor/      # Executor impl, context, retry, budget gate
├── secrets/       # SecretsProvider interface + env impl
├── telemetry/     # OTEL spans and metrics
├── cli/           # click commands
└── settings.py
```

## Logging
- Structured JSON only. One root logger.
- Fields on every line: `ts`, `level`, `logger`, `msg`, `correlation_id`,
  `project_id` (null when unavailable), `event_id` (null when unavailable).
- No secret values. `Secret.__repr__`/`__str__` return `<redacted>`.

## Testing
- `pytest`. Acceptance suites under `acceptance/accept-N/`.
- Fixtures are factory functions, not state-builders.
- Fake model provider in all acceptance tests. Real provider only via
  `USF_LIVE_SMOKE=1`.
- `skip` and `xfail` are banned. CI fails on any committed skip marker.

## Idempotency — natural keys
- `workflow.signal`: `(project_id, signal_name, payload_hash)`
- `approval.recorded`: `(project_id, phase, artifact_id)`
- `override.recorded`: `(project_id, reason_hash, target_event_id)`
- `invocation.started`: `(project_id, cell_id, cell_version, input_artifact_id)`
- `artifact.registered`: `(project_id, content_hash)`
- New operations require a spec amendment before use.

## Protected paths (guard-enforced on every slice diff)
`acceptance/`, `contracts/`, `docs/adr/`, `transitions.yaml`,
`BUILD_STATE.md`, `docs/DEFERRED.md`, `docs/UI_CONVENTIONS.md`,
`docs/interface-snapshot.json`, `CONVENTIONS.md`, `README.md`,
`pyproject.toml`. Migrations already applied at the base ref. New
protections require a ledger ruling (Ruling 43).

## Style
- `ruff` clean, `mypy --strict` clean on source paths only. No `# type: ignore`
  without a reason comment.
- No globals. No mutable default arguments. No `eval`/`exec`.

## Quality-gate scope
- Source paths are `usf/` (when it exists) plus `scripts/` and `tests/`.
- Frozen `acceptance/` is excluded from ruff, ruff-format, mypy, and coverage.
  Behavior is enforced by pytest; source hygiene is approver-owned (ADR 0018).
- Slice 0: scope is `scripts tests` (no `usf/` yet). Slice 1 onward: `usf scripts tests`.

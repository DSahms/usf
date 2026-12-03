# ADR 0021 - Interface snapshot amendment: IdempotencyStore

Status: accepted - Date: 2026-12-01 - Approver: sole approver

## Context
The audit found IdempotencyStore (get_or_execute, key_hash in
usf/services/idempotency.py, specified by ADR 0013) has no snapshot entry,
while the six ADR 0009 interfaces do. ADR 0009 requires a new ADR, a
version bump, and sole approver sign-off for any amendment. This ADR is
the new-ADR leg; sole approver approval on 2026-12-03 is the sign-off
leg; the frozen_at bump in docs/interface-snapshot.json is the version
leg. There is no per-interface version marker in code to bump
(IdempotencyStore is a module of two functions, not a Contract subclass
with SCHEMA_VERSION).

## Decision
- IdempotencyStore ["get_or_execute", "key_hash"] is added to the frozen
  interfaces in docs/interface-snapshot.json.
- frozen_at moves from v0.7b.1 to v0.19 (current approved baseline).
- No code changes: the implementation already exists and is covered by
  existing acceptance tests (accept-03, accept-07-5).

## Consequences
- Seven frozen interfaces. Future Milestone 4 slices must not alter
  IdempotencyStore signatures without a new amendment ADR.
- docs/interface-snapshot.json remains advisory: no protected test
  asserts its exact contents.

## Affected slices / interfaces
IdempotencyStore; Milestone 4 and everything after.

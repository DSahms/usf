# ADR 0001 — Events are an audit ledger, not event sourcing

Status: accepted · Date: 2026-12-01 · Approver: sole approver

## Context
We need audit and reproducibility. Two viable designs: event sourcing (events
are the source of truth, state rebuilt by projection/replay) and audit ledger
(state tables are authoritative, events record what happened).

## Decision
Audit ledger. PostgreSQL state tables hold current state. Events are
append-only and record every transition with full context. There are no
projections and no replay-to-rebuild at runtime.

## Consequences
- Replay is a *consistency test*, not a runtime mechanism.
- State changes and events commit in the same transaction (see ADR 0005, 0012).
- Outbox rows are written in the same transaction; relay is deferred.

## Affected
Slices 03, 05, 06, 13c. `EventWriter` (frozen at 7.5).

# ADR 0015 — Concurrency model (resolves O5)

Status: accepted · Date: 2026-12-01 · Approver: sole approver

## Context
Cell configs declare a `concurrency` field, but worker leasing and multi-worker
are deferred. What does "concurrency" mean in Foundation?

## Decision
The Foundation Release is **strictly serialized**: one process, one invocation
at a time.

- The `concurrency` field is parsed and validated. In Foundation it must equal
  `1`. Values `> 1` are rejected with `ConcurrencyUnsupported`.
- `Executor` is single-threaded by contract.
- Multi-worker and leasing arrive with Durable Execution (Milestone 3).

## Consequences
- A second concurrent invocation raises `ConcurrencyUnsupported`.
- Slice 09 rejects `concurrency > 1` at config load; slice 11a asserts the
  serialization property.

## Affected
Slices 09, 11a.

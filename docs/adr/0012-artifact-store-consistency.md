# ADR 0012 — Artifact store / database consistency contract (resolves O2)

Status: accepted · Date: 2026-12-01 · Approver: sole approver

## Context
PostgreSQL transactions and the local CAS are two persistence systems. If the
process dies between them, what happens?

## Decision
Strict write order and one invariant:

- **Write order:** CAS write first (immutable blob), then a single DB
  transaction that records artifact row, event, and outbox row together.
- **Invariant:** no DB artifact record exists without a corresponding CAS blob.
  The reverse (blob without DB record) is allowed and harmless.
- **Recovery:** a process kill between CAS write and DB commit leaves an orphan
  blob. Orphan blobs are inert; a sweep is deferred to a future background job.
  `LocalCasStore.list_orphans()` returns them for observability.
- **Rejection:** a DB transaction that cannot reference a committed blob is
  rolled back. No "DB record with dangling storage reference" path exists.
- **Hash verification:** every read verifies the hash against the content.

## Consequences
- Slice 06 acceptance tests assert the invariant holds after forced failures.

## Affected
Slices 03, 06. `ArtifactStore` (frozen at 7.5).

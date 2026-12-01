# ADR 0003 — Local CAS first; outbox without relay

Status: accepted · Date: 2026-12-01 · Approver: sole approver

## Context
Artifacts need content-addressed storage for immutability and hash
verification. Outbox needs to exist so external consumers can be added later
without changing the writer.

## Decision
- Local filesystem CAS at `cas/<first2>/<hash>`, blobs immutable.
- Outbox table written in the same transaction as events and state.
- No outbox relay worker in Foundation. The table is populated but not consumed.

## Consequences
- S3 adapter is a drop-in later (Milestone 7).
- Orphan blobs (CAS write succeeds, DB commit fails) are inert; sweep is
  deferred (see ADR 0012).

## Affected
Slices 03, 06. `ArtifactStore` (frozen at 7.5).

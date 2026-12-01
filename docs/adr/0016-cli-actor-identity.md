# ADR 0016 — CLI actor identity and authorization (resolves O6)

Status: accepted · Date: 2026-12-01 · Approver: sole approver

## Context
Actor identity is required for approvals and overrides. The Foundation Release
is CLI-only. How is identity established and enforced?

## Decision
- `--actor <id>` flag on CLI commands; `USF_ACTOR` env fallback.
- `actors` table: `id text PK, role text ('administrator' | 'operator'),
  created_at timestamptz`. Seeded from a bootstrap file, edited only by the
  approver.
- Approvals and overrides require role `administrator`. Other operations
  require at least `operator`. Unknown actors raise `UnknownActor`; wrong role
  raises `ActorUnauthorized`.
- The resolved `actor_id` is persisted in every event's `actor` field and in
  the approval/override record.
- **No password in Foundation.** The CLI runs on a trusted host by a single
  user. Authentication arrives with Administration.

## Consequences
- Slice 13a tests operator role; 13b tests administrator role.

## Affected
Slices 01, 13a, 13b.

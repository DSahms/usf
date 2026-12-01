# ADR 0010 — Isolation policy for Foundation

Status: accepted · Date: 2026-12-01 · Approver: sole approver

## Context
The analyst cell runs no code (ADR 0002), so isolation in Foundation is about
data, not process sandboxing. But the boundary must be enforced and tested now
so later code-executing cells inherit a proven model.

## Decision
- Isolation is enforced at three layers: storage (queries scoped by
  `project_id`), execution (context package only — no raw project state), and
  retrieval (artifact reads check project).
- `Executor` stub interface exists and is frozen at 7.5.
- Cross-project denial tests are part of every relevant slice's acceptance.
- Slice 15 enumerates the full isolation sweep.
- **CAS access model:** CAS blobs are global (content-addressed by definition);
  project scoping is enforced at the artifact-reference layer, not the blob
  layer. A direct CAS hash read does **not** leak project state because blobs
  carry no metadata and are only reachable via a project-scoped artifact row.
  This resolves slice 15 invariant I10: the test asserts that no project-scoped
  API returns another project's artifact row; CAS hashes themselves are opaque.

## Consequences
- Docker sandbox becomes a locked criterion with the first code-executing cell.

## Affected
Slices 06, 11a, 15.

# ADR 0018 — Frozen acceptance tests are exempt from builder quality gates

Status: accepted · Date: 2026-12-01 · Approver: sole approver

## Context
Three approver spec defects surfaced identically during slice 0: mypy strict,
ruff check, and import-mode all failed on frozen acceptance tests authored by
the approver. The builder could not fix them (protected paths) and could not
pass CI (gates require them clean). This is a structural deadlock whenever any
approver-authored frozen file has a lint/format/type defect.

## Decision
Frozen acceptance tests are exempt from all builder-side quality gates:
ruff (check and format), mypy, and coverage. pytest runs them; behavioral
enforcement is their own assertions. Source hygiene of frozen tests is
approver-owned and handled out-of-band at slice boundaries.

## Consequences
- Quality-gate scope: `ruff check <src paths>`, `mypy <src paths>`,
  `pytest tests acceptance`.
- When a package tree does not yet exist, scope narrows to paths that do.
- Any approver defect in frozen tests is a hygiene issue, not a slice blocker.

## Affected
All slices. Codifies rulings 1, 3, 6.

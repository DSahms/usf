# ADR 0009 — Interface freeze list and amendment procedure

Status: accepted · Date: 2026-12-01 · Approver: sole approver

## Context
Without an explicit freeze, weak builders restructure interfaces mid-stream
and every subsequent slice drifts.

## Decision
After slice 7.5 is accepted, the following interfaces are **frozen**:
- `WorkflowEngine`
- `EventWriter`
- `ArtifactStore`
- `Contract` (base class)
- `Executor` (stub)
- `Settings`

Amendment requires: a new ADR, a version bump to the interface, and sole
approver sign-off. In-slice edits are rejected.

## Consequences
- Slice 7.5 commits a snapshot file for the six interfaces; test
  `test_frozen_interfaces_unchanged_since_tag` compares against it.

## Affected
Slices 05, 03, 06, 07a, 7.5, 11a and everything after.

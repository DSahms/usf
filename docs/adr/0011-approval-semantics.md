# ADR 0011 — Approval semantics (resolves O1)

Status: accepted · Date: 2026-12-01 · Approver: sole approver

## Context
§3.1 listed `Specification Draft → Specification Approval (human gate) →
Planning`. A8 said the workflow ends when the admin "approves the requirements
artifact and the project reaches Specification Draft." Those disagree.

## Decision
There is exactly **one** administrator approval in the Foundation Release: the
**Specification Approval gate acting on an already-created Specification Draft**.

- The analyst cell produces the requirements artifact; the orchestrator admits
  it and the workflow transitions `analysis → spec_draft`.
- The Specification Draft **exists** as an artifact before any approval.
- Admin approval is a CLI signal that drives
  `spec_draft → specification_approval`.
- `specification_approval` is the **terminal phase**. No later transition is
  active in the Foundation Release.
- Approval does not authorize creation of the draft; it approves a draft that
  already exists.
- The customer approval gate (later, Kiosk milestone) is a **different** gate,
  out of scope here.

## Consequences
- `transitions.yaml` encodes the terminal transition as
  `spec_draft_to_specification_approval` with `requires: [actor_role_administrator,
  spec_draft_artifact_exists]`.
- Slice 13b and 13c acceptance tests assert this.

## Affected
Slices 04, 05, 13a, 13b, 13c. Supersedes 0008.

# ADR 0014 — Cost accounting and budget scope (resolves O4)

Status: accepted · Date: 2026-12-01 · Approver: sole approver

## Context
Hard budgets are enforced, but the scope, retry treatment, and unknown-cost
handling were unspecified.

## Decision
- **Scope:** cell **and** agent budgets, both enforced. Project aggregate is
  surfaced but does not drive a pause.
- **Retries:** count against the same invocation budget envelope.
- **Price snapshot:** the provider price at call time is stored with the
  invocation. Historical cost is never re-derived from a current price list.
- **Unknown / delayed cost:** fail closed — pause or escalate; never record zero.
- **Manual live smoke:** recorded separately; not counted against CI envelopes.

## Consequences
- Slice 10b implements metering; slice 11c enforces inside the executor.

## Affected
Slices 10b, 11b, 11c.

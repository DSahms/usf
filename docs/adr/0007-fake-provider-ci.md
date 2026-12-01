# ADR 0007 — CI uses a fake provider; one manual live smoke

Status: accepted · Date: 2026-12-01 · Approver: sole approver

## Context
Real model calls in CI are non-deterministic, slow, and cost money. But we
must prove the adapter reaches a real provider at least once.

## Decision
- CI never calls a real model. It uses `FakeGatewayA` and `FakeGatewayB`
  (different wire shapes) via the adapter.
- One manual live-model smoke run is part of the Definition of Done. It is run
  by the approver, recorded in `BUILD_STATE.md`, and never automated.
- The live smoke path is gated by `USF_LIVE_SMOKE=1`.

## Consequences
- Compatibility is demonstrated in CI; reachability is demonstrated manually.
- The two CI providers need not both be live (see ADR 0017).

## Affected
Slices 10a, 11a, 14.

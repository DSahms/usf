# ADR 0017 — Live-model acceptance: compatibility vs smoke (resolves O7)

Status: accepted · Date: 2026-12-01 · Approver: sole approver

## Context
A7 says CI uses a fake provider. Definition of Done says "two providers or
compatible endpoints." These need to be distinguished.

## Decision
- **Compatibility** is demonstrated in CI: `FakeGatewayA` and `FakeGatewayB`
  with deliberately different wire shapes both pass the same conformance suite
  through the `ModelGateway` adapter. Neither fake is a real provider.
- **Reachability** is demonstrated once, manually: a single live-model smoke
  run against a real provider, gated by `USF_LIVE_SMOKE=1`, recorded in
  `BUILD_STATE.md`.
- The two CI providers need **not** both be live.

## Consequences
- Definition of Done: compatibility + one smoke.
- Slice 10a implements both fakes; slice 11a wires the adapter.

## Affected
Slices 10a, 11a, 14.

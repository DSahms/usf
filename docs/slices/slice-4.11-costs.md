# Slice 4.11 - Cost dashboard (Milestone 4, P7)

Status: proposed - Date: 2026-12-05

Scope per Ruling 47 (P7 = operator actions). Read-only cost surface over
the slice 10 metering service (usf/services/cost.py: PriceTable, Budget,
InvocationMeter, list_cost_records). No writes, no new metering.

## Context
Every invocation meters prompt/completion tokens and USD against cell and
agent budgets (slice 10b, ADR 0014). The dashboard shows: cost by project,
by cell, and by agent (totals as text with the currency word, never color
alone); budget limits displayed next to actuals; the price-table version
shown verbatim from the service; unknown cost shown as "charged at max"
(the slice 10 unknown-price rule, surfaced as text). Seeded cost rows in
tests use fake gateway responses; no live provider is contacted.

## Scope (in)
- Cost page (new `/costs` route + rail entry): project pick-list with
  default; per-project totals; breakdown tables by cell and by agent
  (tokens + USD as text); budget limits next to actuals; price-table
  version line; unknown-cost rows rendered "charged at max".
- Empty state when a project has no cost rows (not a traceback, not a
  zero-misleading row); cross-project reads denied, never leaked.
- Admin required on every route (session parity).
- ADR 0019 gates: axe zero serious/critical, 44px minimum targets,
  click-only path, status never by color alone. GET-only page (no POST).

## Scope (out)
- Approvals/invocation behaviors (slices 4.9/4.10); metering or pricing
  changes (slice 10 owns those); wizard/read surfaces (P4-P6).

## DB note (P6 lesson)
- Cost rows live in Postgres (cost_records); tests REQUIRE DATABASE_URL
  for live-row assertions. Without it, frozen tests render seeded totals
  from an in-memory cost stub with the same view contract (project/cell/
  agent totals, budget lines, price version, unknown-at-max text);
  DB-backed assertions are marked and skip cleanly so no frozen test
  fails for lack of DATABASE_URL.

## Acceptance
- New frozen tests in acceptance/accept-32/ (count in
  scripts/accept_manifest.json): totals by project/cell/agent from seeded
  rows; budget limits shown; price-table version verbatim; unknown cost
  as "charged at max"; empty state for costless project; cross-project
  denial; axe; 44px; click-only; pass with and without DATABASE_URL per
  the DB note.
- Amendment: none to accept-24..29.
- Held-out at D:/dev/OpenAnthropicSeek/usf-heldout/p7/. Gates per
  docs/PROMPT_RULES.md.

## Affected
Milestone 4 only. Touches usf/web/ (cost routes) and reads
usf/services/cost.py (no service changes). No new dependencies. No ADR
change. No protected-path edit.

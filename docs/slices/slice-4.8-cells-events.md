# Slice 4.8 - Cell manager and event viewer (Milestone 4, P6)

Status: proposed - Date: 2026-12-04

Replaces the Roster half of docs/slices/slice-4.7-keys-roster-steps.md
(drifted: static roster scope whose page behavior P5 4.5 already ships).
Scope per Ruling 47 (P6 = read surfaces). Covers the two remaining read
surfaces: cells and events.

## Context
Roster save (P5 4.5) persists entries through progress selections hydrated
to agent_versions. The cell manager lists those cells and shows one cell
with its version history (immutable versions, latest pinned; version on
invocation is P7). The event viewer pages the audit ledger filtered by
project and event type, partition-aware (ADR 0005 monthly partitions), and
read-only: no write, replay, or delete control anywhere on the page.

## Scope (in)
- Cell manager page (new `/cells` routes + rail entry): list all cells
  (name + latest version + primary agent as text); detail shows one cell
  scoped to its project with full version history ascending, pinned
  version selectable; unknown cell renders the empty state, not a
  traceback.
- Event viewer page (new `/events` route + rail entry): paged list (page
  size fixed server-side, next/prev click controls), filter by project id
  and event type as pick-lists with defaults; rows render event type,
  version, actor, created_at as text; partition-aware query (created_at
  range on the partitioned events table); strictly read-only.
- Admin actor required on every new route (session.require_operator
  parity with wizard routes); cross-project reads denied, never leaked.
- ADR 0019 gates on every new page: axe zero serious/critical, 44px
  minimum targets, click-only path, status never by color alone.

## Scope (out)
- Version-on-invocation selection, approvals, manual invocation, cost
  dashboard (P7); live probing (slice 4.7); wizard behaviors (P4/P5).

## Acceptance
- New frozen tests in acceptance/accept-29/ (count in
  scripts/accept_manifest.json): cell list renders seeded cells; detail
  shows ascending versions + pinned selection; unknown cell empty state;
  events paged with next/prev; project/type filters narrow rows;
  read-only (no write/replay/delete control in served HTML); cross-project
  denial; axe; 44px; click-only.
- Amendment: none to accept-24/25/26 (P5 tests keep passing unchanged).
- Held-out at D:/dev/OpenAnthropicSeek/usf-heldout/p6/. Gates per
  docs/PROMPT_RULES.md.

## Affected
Milestone 4 only. Touches usf/web/ (cells/events routes) and usf/services/
(cell version reads, event queries). No new dependencies. No ADR change.
No protected-path edit.

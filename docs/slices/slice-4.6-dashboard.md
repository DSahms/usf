# Slice 4.6 - Dashboard read surface (Milestone 4, P6)

Status: proposed - Date: 2026-12-04

Replaces docs/slices/slice-4.6-models-step.md (drifted: Models-step spec
whose scope the P5 4.5 work already absorbed; the Models page, dropdown
default, saved selection, and verdict line ship in accept-20/accept-26).
Scope per Ruling 47 (P6 = read surfaces: dashboard with real Check
everything, cell manager, event viewer). Resolves C3 for the dashboard.

## Context
The wizard (Ruling 44 rail, P4/P5) collects setup choices; the dashboard
shows what they mean. Step 1 grounds the store, step 2 picks the default
model source, steps 3-4 attach credentials and assign providers. The
dashboard renders one status row per step from saved progress/selections
plus the review block (P5 4.5 shape reused, not reimplemented), and Step "5
of 5 - Saved automatically" stays accurate. Real per-provider probing
(C3) happens on the Check-everything page, which the dashboard links by
click; the dashboard itself renders stored state, never live probes.

## Scope (in)
- Dashboard page (new `/dashboard` route + rail entry): one status row per
  Ruling 44 step from saved progress/selections (Database store, Models
  provider + base URL, Keys pending/pasted state, Roster preset/entries,
  Check setup-complete marker), each as text plus a non-color cue; project
  name + phase from the project service when present, empty-state text
  when no project exists.
- Project detail/isolation/empty: detail renders only its own project's
  rows (scoped reads; cross-project access denied, never leaked); unknown
  project id renders the empty state, not a traceback.
- Click-only path rail -> dashboard -> check; progress saved on render.
- ADR 0019 gates on every new page: axe zero serious/critical, 44px
  minimum targets, click-only path, status never by color alone.

## Scope (out)
- Live per-provider probing (Check-everything page, slice 4.7); cell
  manager and event viewer (slice 4.8); wizard step behaviors (P4/P5 own
  those); approvals/invocation/costs (P7).

## Acceptance
- New frozen tests in acceptance/accept-27/ (count in
  scripts/accept_manifest.json): per-step rows render stored choices;
  detail scoped to its project (other-project rows absent); unknown id
  shows the empty state; click-only rail->dashboard->check path; axe;
  44px targets; status text plus cue.
- Amendment: none to accept-20/accept-21 verdict-shape tests (they keep
  passing unchanged); C3 verdict content is slice 4.7 scope.
- Held-out at D:/dev/OpenAnthropicSeek/usf-heldout/p6/. Gates per
  docs/PROMPT_RULES.md.

## Affected
Milestone 4 only. Touches usf/web/ (dashboard routes) and usf/services/
(reads via projects/cells/artifacts services). No new dependencies. No ADR
change. No protected-path edit.

# Slice 4.2 - Wizard step navigation and progress persistence (Milestone 4)

Status: proposed - Date: 2026-12-03

TO-CONFIRM: HANDOFF5.md / HANDOFF4.md are not on disk and the Master Plan
artifact (https://claude.ai/artifact/XMW5JjDohtMaaWvUVhzVR6) requires a
login this session cannot provide, so the exact Master Plan partition of
slices 4.2/4.3/4.4 could not be checked. This spec covers only the
ADR 0019 persistence behavior plus click-only step navigation through
the Ruling 44 flow (Database, Models, Keys, Roster, Check everything).
Anything beyond it is out until the user confirms.

## Context
The first-run wizard walks the five Ruling 44 steps. An operator may be
interrupted at any point, so progress is saved after every step and
resumes after a restart; a field error must never clear other input
(both per ADR 0019). Navigation is pointer-only per ADR 0019 and Look A
per docs/UI_CONVENTIONS.md.

## Scope (in)
- Click-only navigation across the five steps in order: Database (1),
  Models (2), Keys (3), Roster (4), Check everything (5). No mandatory
  typing anywhere; free text always optional.
- Progress saved after every step; after a full server restart the
  wizard resumes on the saved step with all prior input intact.
- A field validation error on one field never clears any other input
  on the page; the error is shown as text plus a non-color cue
  (ADR 0019: status never by color alone).
- The "Step N of 5 - Saved automatically" line stays accurate on every
  step, including after resume.

## Scope (out)
- Provider registry contents and endpoint Test/category behavior
  (slice 4.0 owns the registry; slice 4.3 owns the selectors).
- First-run assembly and the Check-everything verdict rendering
  (slice 4.4 owns those).

## Acceptance
- Frozen tests in acceptance/accept-18/ (count recorded in
  scripts/accept_manifest.json): click-only end-to-end path through all
  five steps; save-after-every-step then restart-and-resume; field error
  preserves all other input; status cues carry text, not color alone;
  axe zero serious/critical on every wizard page; 44px minimum targets.
- Held-out tests (Ruling 40) live outside the repo at
  D:\dev\OpenAnthropicSeek\usf-heldout\p2\ and run at close-out.
- Gates: package P2 close-out runs accept-18 plus ruff, format,
  mypy strict, unit tests, skip-ban, deferral, protected-path guard,
  report, caps, writable-paths checks per packages/p2.json.

## Affected
Milestone 4 only (extends `usf/web` from slice 4.1; touch no other
slice). Server-side progress store only; no new dependencies.

# Slice 4.5 - Database step and connection check (Milestone 4)

Status: proposed - Date: 2026-12-03

TO-CONFIRM: HANDOFF5.md / HANDOFF4.md are not on disk and the Master
Plan artifact (https://claude.ai/artifact/XMW5JjDohtMaaWvUVhzVR6)
requires a login this session cannot provide, so the exact Master Plan
wording for slices 4.5-4.8 could not be checked. This spec covers only
the Database step (step 1) of the approved Ruling 44 flow: connection
status, local-store selection, and the Check-everything verdict input.
Anything beyond it is out until the user confirms.

## Context
Step 1 of the Ruling 44 flow grounds the wizard: the Database step
shows the local store connection status and lets the operator confirm
the store before Models, Keys, Roster, and Check everything run. Slice
4.4 owns the overall assembly; this slice owns the Database page
content and its verdict contribution. Look A comes from
docs/UI_CONVENTIONS.md; accessibility gates come from ADR 0019 (axe,
44px targets, click-only path, text-plus-cue status); provider rules
match P2 (dropdown default FREE-LLM, fake providers in tests, keys
paste-only in `.env.local`, never printed, logged, stored, or
committed).

## Scope (in)
- Database page: local store status row with text-plus-cue status
  ("Database ready: local store connected" with ok dot), reachable by
  click from the step rail and the step-1 link.
- Database verdict input to Check everything: step 1 renders one
  verdict line with text plus a non-color cue.
- Saving the Database visit as progress (step 1 saved after render)
  so resume lands correctly.

## Scope (out)
- Provider registry, selectors, Test/category behavior (P2 owns
  those); Models, Keys, Roster, Check-everything page behavior
  (slices 4.6-4.8 own those); real database wiring beyond the local
  store status display.

## Acceptance
- Frozen tests in acceptance/accept-20/ (count recorded in
  scripts/accept_manifest.json): Database page renders by click with
  the exact status text and a non-color cue; verdict line present on
  /check with text; axe zero serious/critical; 44px minimum targets;
  Step 1 line accurate.
- Held-out tests (Ruling 40) live outside the repo at
  D:\dev\OpenAnthropicSeek\usf-heldout\p3\ and run at close-out.
- Gates: package P3 close-out runs accept-20 plus ruff, format,
  mypy strict, unit tests, skip-ban, deferral, protected-path guard,
  report, caps, writable-paths checks per packages/p3.json.

## Affected
Milestone 4 only (extends `usf/web` from slice 4.4; touch no other
slice). No new dependencies.

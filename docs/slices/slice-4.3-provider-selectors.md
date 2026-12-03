# Slice 4.3 - Provider and roster selectors (Milestone 4)

Status: proposed - Date: 2026-12-03

TO-CONFIRM: HANDOFF5.md / HANDOFF4.md are not on disk and the Master Plan
artifact (https://claude.ai/artifact/XMW5JjDohtMaaWvUVhzVR6) requires a
login this session cannot provide, so the exact Master Plan partition of
slices 4.2/4.3/4.4 could not be checked. This spec covers only the
selector UI over the slice 4.0 registry for the Models (2), Keys (3),
and Roster (4) steps. Anything beyond it is out until the user confirms.

## Context
Steps 2-4 of the Ruling 44 flow each need a provider choice: Models
picks the default model source, Keys attaches a key to a provider, and
Roster assigns providers per roster entry. Every selector is the same
provider dropdown bound to the slice 4.0 registry, pre-selected to
FREE-LLM (DEFAULT). Paste-only keys and pointer-only operation come
from ADR 0019; Look A comes from docs/UI_CONVENTIONS.md.

## Scope (in)
- The slice 4.0 provider dropdown on the Models, Keys, and Roster
  steps, always pre-selected to FREE-LLM (DEFAULT).
- Per-selector Test button: queries that selector's provider endpoint
  and rebuilds that selector's category pick-list from the response
  (never hardcoded; fake providers in tests).
- Keys step: one masked paste-only field per provider key, each with
  Paste and Test buttons. Keys live in `.env.local` only; never
  printed, logged, echoed, stored in the database, or committed.
- Roster step: each roster entry carries its own provider dropdown;
  several providers coexist, each call going to its own base_url.

## Scope (out)
- Registry schema and endpoint plumbing (slice 4.0 owns those).
- Step navigation and progress persistence mechanics (slice 4.2 owns
  those) and first-run assembly (slice 4.4 owns that).

## Acceptance
- Frozen tests in acceptance/accept-18/ (count recorded in
  scripts/accept_manifest.json), shared with slice 4.2: each of steps
  2-4 renders the provider dropdown defaulted to FREE-LLM; a selector
  Test rebuilds only its own pick-list from fake endpoint data;
  key fields are masked with empty value attributes and no key
  material reaches logs or the database.
- Held-out tests (Ruling 40) live outside the repo at
  D:\dev\OpenAnthropicSeek\usf-heldout\p2\ and run at close-out.
- Gates: package P2 close-out runs accept-18 plus ruff, format,
  mypy strict, unit tests, skip-ban, deferral, protected-path guard,
  report, caps, writable-paths checks per packages/p2.json.

## Affected
Milestone 4 only (extends `usf/web` from slice 4.1; touch no other
slice). No new dependencies.

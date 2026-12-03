# Slice 4.7 - Keys and Roster steps (Milestone 4)

Status: proposed - Date: 2026-12-03

TO-CONFIRM: HANDOFF5.md / HANDOFF4.md are not on disk and the Master
Plan artifact (https://claude.ai/artifact/XMW5JjDohtMaaWvUVhzVR6)
requires a login this session cannot provide, so the exact Master Plan
wording for slices 4.5-4.8 could not be checked. This spec covers only
the Keys step (step 3) and the Roster step (step 4). Anything beyond it
is out until the user confirms.

## Context
Steps 3-4 of the Ruling 44 flow attach credentials and assign
providers. The Keys page offers one masked paste-only field per
provider key with Paste and Test buttons (ADR 0019); the Roster page
gives each roster entry its own provider dropdown so several providers
coexist. Keys live in `.env.local` only and are never printed, logged,
echoed, stored in the database, or committed. Provider rules match P2
(dropdown default FREE-LLM; fake providers in tests).

## Scope (in)
- Keys page: masked paste-only key field (no value attribute in
  served HTML), Paste and Test buttons per key, provider dropdown
  defaulted to FREE-LLM.
- Roster page: per-entry provider dropdown, each entry's Test call
  addressed to its own provider base_url.
- Keys verdict input (pending until pasted) and Roster verdict input
  to Check everything, each with text plus a non-color cue.
- A field error on Keys never clears other input on the page.

## Scope (out)
- Registry contents and endpoint plumbing (P2 owns those); Database,
  Models, Check-everything page behavior (slices 4.5/4.6/4.8 own
  their pages); real credentials or real endpoints.

## Acceptance
- Frozen tests in acceptance/accept-21/ (count recorded in
  scripts/accept_manifest.json): key field masked with no value in
  served HTML; Paste/Test buttons present; roster dropdowns per entry
  defaulted to FREE-LLM; field error preserves other input; verdict
  lines present on /check; no key material in logs, DB, or repo.
- Held-out tests (Ruling 40) live outside the repo at
  D:\dev\OpenAnthropicSeek\usf-heldout\p3\ and run at close-out.
- Gates: package P3 close-out runs accept-21 plus ruff, format,
  mypy strict, unit tests, skip-ban, deferral, protected-path guard,
  report, caps, writable-paths checks per packages/p3.json.

## Affected
Milestone 4 only (extends `usf/web` from slice 4.4; touch no other
slice). No new dependencies.

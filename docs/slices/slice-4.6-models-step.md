# Slice 4.6 - Models step and provider default (Milestone 4)

Status: proposed - Date: 2026-12-03

TO-CONFIRM: HANDOFF5.md / HANDOFF4.md are not on disk and the Master
Plan artifact (https://claude.ai/artifact/XMW5JjDohtMaaWvUVhzVR6)
requires a login this session cannot provide, so the exact Master Plan
wording for slices 4.5-4.8 could not be checked. This spec covers only
the Models step (step 2): provider dropdown default and default-model
status. Anything beyond it is out until the user confirms.

## Context
Step 2 of the Ruling 44 flow picks the default model source. The
Models page shows the provider dropdown pre-selected to FREE-LLM
(DEFAULT) with its default model, plus a Test button that reports the
status in text. P2 built the registry and selector; this slice pins the
Models page contract. Provider rules match P2 (FREE-LLM
http://127.0.0.1:4000/v1 model auto:coding; freeLLMAPI
http://127.0.0.1:31415/v1 model auto; META https://api.meta.ai/v1
muse-spark-1.3-contributor and muse-wonder-1.0; never hardcode FREE-LLM
category names; fake providers in tests).

## Scope (in)
- Models page: provider dropdown (all three providers, default
  FREE-LLM), default-model status row with text ("Works" plus
  "default model"), Test button.
- Provider selection persists as a non-secret selection; revisiting
  Models shows the saved selection.
- Models verdict input to Check everything: step 2 renders one verdict
  line with text plus a non-color cue.

## Scope (out)
- Registry contents and endpoint plumbing (P2 owns those); Keys,
  Roster, Check-everything page behavior (slices 4.5/4.7/4.8 own
  their pages); real endpoint calls in tests.

## Acceptance
- Frozen tests in acceptance/accept-20/ (count recorded in
  scripts/accept_manifest.json), shared with slice 4.5: dropdown
  lists three providers defaulted to FREE-LLM; saved selection
  survives revisit; verdict line present on /check; no real endpoint
  contacted.
- Held-out tests (Ruling 40) live outside the repo at
  D:\dev\OpenAnthropicSeek\usf-heldout\p3\ and run at close-out.
- Gates: package P3 close-out runs accept-20 plus ruff, format,
  mypy strict, unit tests, skip-ban, deferral, protected-path guard,
  report, caps, writable-paths checks per packages/p3.json.

## Affected
Milestone 4 only (extends `usf/web` from slice 4.4; touch no other
slice). No new dependencies.

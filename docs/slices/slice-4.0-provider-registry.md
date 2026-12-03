# Slice 4.0 - Provider registry with per-provider base_url (Milestone 4)

Status: proposed - Date: 2026-12-03

TO-CONFIRM: HANDOFF5.md / HANDOFF4.md are not on disk and the Master Plan
artifact (https://claude.ai/artifact/XMW5JjDohtMaaWvUVhzVR6) requires a
login this session cannot provide, so the exact Master Plan wording for
slice 4.0 could not be checked. This spec covers only what the P2 prep
task authorizes below. Anything beyond it is out until the user confirms.

## Context
Several providers must coexist in the admin GUI, each with its own API
endpoint. The registry maps a provider name to its base_url, default
model, and category pick-list source so the wizard (slices 4.2-4.4) can
offer a provider dropdown on every provider and roster selector
(Ruling 44 fixes the wizard flow; ADR 0019 fixes paste-only keys and
Look A comes from docs/UI_CONVENTIONS.md).

## Scope (in)
- Provider registry with one base_url per provider:
  - FREE-LLM (DEFAULT): base_url `http://127.0.0.1:4000/v1`,
    default model `auto:coding`.
  - freeLLMAPI: base_url `http://127.0.0.1:31415/v1`,
    default model `auto`.
  - META: base_url `https://api.meta.ai/v1`, models
    `muse-spark-1.3-contributor` and `muse-wonder-1.0`.
- Provider dropdown on every provider and roster selector in the wizard,
  pre-selected to FREE-LLM (DEFAULT). Pointer-only per ADR 0019.
- The Test button queries the selected provider's endpoint and builds
  the category pick-list from what the endpoint returns. Real category
  names are unknown, so they are never hardcoded; tests use fake
  providers with fake category names.
- FREE-LLM is a tool the user runs himself. "Check everything" must say
  plainly "FREE-LLM is not running" when its endpoint is unreachable,
  and the app must never try to start it (no subprocess, no launcher).
- Secrets stay paste-only per ADR 0019: masked field, Paste and Test
  buttons, kept in `.env.local` only. Never printed, logged, stored in
  the database, or committed. All tests use fake providers and fake keys.

## Scope (out)
- Wizard step navigation, progress persistence, first-run assembly
  (slices 4.2-4.4 own those).
- Real provider credentials, real category names, any new dependency.

## Acceptance
- Frozen tests in acceptance/accept-17/ (count recorded in
  scripts/accept_manifest.json): dropdown lists the three providers with
  FREE-LLM pre-selected; each provider's Test call hits its own base_url
  (fake transports); category pick-list renders endpoint-returned names
  verbatim; unreachable FREE-LLM yields the exact "not running" message
  with no start attempt; no key material in logs, DB, or the repo.
- Held-out tests (Ruling 40) live outside the repo at
  D:\dev\OpenAnthropicSeek\usf-heldout\p2\ and run at close-out.
- Gates: package P2 close-out runs accept-17 plus ruff, format,
  mypy strict, unit tests, skip-ban, deferral, protected-path guard,
  report, caps, writable-paths checks per packages/p2.json.

## Affected
Milestone 4 only (extends `usf/web` from slice 4.1; touch no other
slice). No new dependencies (httpx is already pinned).

# Slice 4.0 - Gateway base_url through the call (Milestone 4, re-split P4)

Status: proposed - Date: 2026-12-04

Replaces docs/slices/slice-4.0-provider-registry.md (drifted: covered only the
usf/web display registry). Scope per drift_m4.txt, Ruling 47 (re-split), Ruling 49
(C2: FREE-LLM stays the pre-selected default, base URL pastable/changeable, every
provider skippable).

## Context
AgentConfig.base_url exists but nothing passes it to the provider call:
LiteLLMGateway.complete never sends base_url/api_base. The admin GUI keeps its own
display registry (usf/web/providers.py, dropdown default FREE-LLM per Ruling 49).
This slice threads the configured base_url through the real gateway call path.

## Scope (in)
- AgentConfig.base_url flows into the provider call in LiteLLMGateway.complete
  (e.g. api_base/base_url argument of the completion function).
- Absent base_url falls back to the environment (documented env var per provider).
- The key comes only from api_key_ref (env name); the base URL is never read from
  the key ref and the key is never read from the base URL.
- No key material and no base-URL secrets in events: gateway errors carry codes
  (MissingApiKey etc.) with redacted context only; tests assert codes, never messages.
- FREE-LLM stays the pre-selected default in the GUI; its base URL is pastable and
  changeable; every provider can be skipped (skip state persists as a non-secret
  selection, never as a key).
- Never hardcode FREE-LLM category names; fakes in all tests; no real endpoint.

## Scope (out)
- Operator session / admin actor / PIN (slice 4.2 owns those). Wizard page behavior
  beyond the dropdown default + skip control (P5 owns that). Dashboard, cells,
  events, approvals, invocation, costs (P6/P7).

## Acceptance
- New frozen tests in acceptance/accept-22/ (count in scripts/accept_manifest.json):
  base_url passed to the completion function; absent base_url falls back to env;
  key resolved only from api_key_ref; error contexts carry no key/base-URL secrets
  (assert on codes); GUI dropdown still defaults FREE-LLM with pastable base URL and
  per-provider skip; axe zero serious/critical; 44px targets; click-only path.
- Amendment under Ruling 50: none to accept-17 (its display-registry tests stay
  valid; the new call-path tests live in accept-22). See docs/slices/amendments-p4.md.
- Held-out tests (Ruling 40) live outside the repo at
  D:\dev\OpenAnthropicSeek\usf-heldout\p4\ and run at close-out.
- Gates: package P4 close-out runs accept-22 plus ruff, format, mypy strict, unit
  tests, skip-ban, deferral, protected-path guard, report, caps, writable-paths.

## Affected
Milestone 4 only. Touches usf/gateway/ (complete signature/call), usf/services/
(agent config use), usf/web/ (dropdown default + pastable base URL + skip). No new
dependencies. No ADR change. No protected-path edit.

## Already satisfied (no builder work)
- AgentConfig.base_url field + api_key_ref env-name pattern (usf/services/agents.py).
- api_key_ref env resolution + MissingApiKey code (usf/gateway/litellm_adapter.py).
- Display registry with FREE-LLM default + probe() helper (usf/web/providers.py).

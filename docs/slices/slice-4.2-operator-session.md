# Slice 4.2 - Operator session: admin actor, PIN, route authorization (Milestone 4, re-split P4)

Status: proposed - Date: 2026-12-04

Replaces docs/slices/slice-4.2-wizard-progress.md for the session scope (the
navigation/persistence half stays as built and tested by accept-18). Scope per
drift_m4.txt, Ruling 47 (re-split), Ruling 48 (C1: keep the Ruling 44 five-step rail;
admin actor created automatically after the Database step with no extra screen;
optional PIN set by clicks on the last step).

## Context
The GUI currently has no session: all routes are unauthenticated, no admin actor is
created, no PIN exists, and the service layer's actor registry is never consulted.
ADR 0019 (A15 trust model, localhost-only, optional PIN) + Ruling 39 govern.

## Scope (in)
- First run creates the admin actor automatically after the Database step, with no
  extra screen (service call into usf/services/actors.py create_actor).
- No password by default on localhost; optional PIN set by clicks on an on-screen
  number pad on the last step (Check everything). Pointer-only per ADR 0019.
- Non-local requests refused (LoopbackOnlyMiddleware already in app.py; extend with
  a test that a non-loopback client gets 403 on every wizard route, not just /).
- Authorization enforced in the SERVICE layer and applied to GUI routes: a small
  service function (e.g. require_operator(actor)) that raises ActorUnauthorized for
  unknown/wrong-role actors; every mutating GUI route calls it; read routes record
  the actor. Tests assert the service function directly (fake sessions) plus one
  GUI-level refusal test.
- No short session timeout: no idle-expiry shorter than the operator's task; tests
  assert no Set-Cookie expiry / no timeout middleware on GUI routes.
- PIN storage: salted hash only (hashlib pbkdf2_hmac, per-install salt in a server-
  side file outside the database, e.g. alongside wizard-state.json). The PIN itself
  is never stored, logged, echoed, or committed. This needs no ADR change (ADR 0006:
  database holds api_key_ref only - PIN hash is not in the database; ADR 0019:
  paste-only secrets, masked field - PIN pad is click-only, masked display).
- axe zero serious/critical on the PIN pad; 44px minimum targets on every pad key;
  click-only path end to end; status never by color alone.

## Scope (out)
- Real wizard writes (test-connection, secrets-provider writes, roster persistence:
  P5). Dashboard, cells, events (P6). Approvals, invocation, costs (P7). Changing
  the five-step rail (frozen by Ruling 48).

## Acceptance
- New frozen tests in acceptance/accept-23/ (count in scripts/accept_manifest.json):
  first Database visit creates the admin actor exactly once (idempotent revisit);
  PIN pad renders 0-9 + clear/enter as real buttons >= 44px, click-only PIN set works
  and the served HTML/state file contains no PIN digits in cleartext (salted hash
  only); non-loopback client refused on all wizard routes; service require_operator
  raises ActorUnauthorized (code actor_unauthorized) for unknown/wrong-role actor;
  mutating route without actor refused; no session-expiry headers/middleware; axe
  clean on PIN pad page.
- Amendment under Ruling 50: none to accept-18 (navigation/persistence tests stay
  valid). See docs/slices/amendments-p4.md.
- Held-out tests (Ruling 40) live outside the repo at
  D:\dev\OpenAnthropicSeek\usf-heldout\p4\ and run at close-out.
- Gates: package P4 close-out runs accept-22 + accept-23 plus ruff, format, mypy
  strict, unit tests, skip-ban, deferral, protected-path guard, report, caps,
  writable-paths.

## Affected
Milestone 4 only. Touches usf/services/ (actor creation on first run helper,
require_operator), usf/web/ (Database-visit hook, PIN pad page + routes, route
authorization calls). No new dependencies (hashlib is stdlib). No ADR change.
No protected-path edit.

## Already satisfied (no builder work)
- LoopbackOnlyMiddleware + serve.py 127.0.0.1 bind (accept-16 test_2/test_7).
- Progress save-after-every-step + restart resume (accept-18 test_2/test_3).
- Actor registry service: create_actor/get_actor/list_actors + roles (usf/services/
  actors.py, tested in slice 13). ActorUnauthorized error code exists.
- EnvSecretsProvider + redacted Secret repr (usf/secrets/provider.py).

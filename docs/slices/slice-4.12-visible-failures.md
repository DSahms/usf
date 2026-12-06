# Slice 4.12 - Visible failures (Milestone 4 follow-up, P8)

Status: proposed - Date: 2026-12-06

Scope: cleanup only, no new feature, no new dependency, no frozen-interface
change. Every `except Exception` in `usf/web/` that swallows an error must
log it with the existing structured logger (`usf/logging.py`). The events
page returns HTTP 503 with visible text instead of an empty-looking list
when the event store cannot be read. `usf/logging.py` itself is read-only;
if it cannot do what is needed, the builder stops with DIAG.

## Context
The web layer grew through P4-P7 with broad `except Exception` fallbacks
that hide real errors. The sharpest case is the events page: a broken
database connection renders an empty-looking list with a small notice
instead of failing loudly. The fix keeps every route, method, status code
(except the new 503), response text, and HTML byte-identical on the happy
path; only the failure path changes from silent to visible.

## Scope (in)
- Log at each swallow site in `usf/web/` with the existing structured JSON
  logger (`usf/logging.py`). Log fields: correlation id (from
  `usf.correlation`), error type name, error code when the exception carries
  one. Never log secret values or raw exception text that could hold one
  (redact; log the type and code, not the message).
- Named sites (all in `usf/web/app.py` unless noted):
  `_payload` (two fallbacks: JSON body, form fields); `set_session_pin`
  (JSON body fallback); `test_key` (probe failure); `check_probe` (per-
  provider probe failure); `_probe_rows` (per-provider probe failure);
  `_write_p7_audit` (audit import/sessionmaker failure and audit write
  failure); `_events_body` (event-store read failure);
  `_roster_models` (`list_models` failure);
  `usf/web/providers.py` `list_models` (endpoint failure fallback).
  Any further `except Exception` found in `usf/web/` by the same scan gets
  the same logging treatment.
- Events page: when the event store raises (`_events_body` failure path),
  return HTTP 503 with the exact visible words "Event store unreachable".
  Healthy path unchanged (same 200, same rows, same paging).
- ADR 0019 gates carry over: axe zero serious/critical, 44px minimum
  targets, click-only path, status never by color alone. No new routes,
  no route signature changes.

## Scope (out)
- No new feature, route, page, or dependency. No change to any frozen
  interface, any existing frozen test, `usf/logging.py`, or any service,
  storage, gateway, executor, or CLI module. Trust-note and split work
  belong to slices 4.13/4.14, not here.

## DB note (P7 lesson, Ruling 56)
- All new tests are DB-free with fakes. No `skipif`/`skip`/`xfail` in any
  frozen `accept-*/test_slice*.py`. Failure paths are injected by
  monkeypatching (a failing fake store/gateway/probe), never by requiring
  a live database. `tripwires skip-ban` must be clean over `acceptance/`.

## Acceptance
- New frozen tests in acceptance/accept-33/ (count in
  scripts/accept_manifest.json): for each named site, inject a failing
  fake and assert exactly one log record with a correlation id and an
  error type and no secret text; events page returns 503 with the words
  "Event store unreachable" when the store raises; healthy events page
  unchanged (200 with the seeded row).
- Golden reference: each test passes against a throwaway reference first;
  the reference is reverted so only specs + frozen tests remain.
- Amendment: none to accept-16..32 (all keep passing unchanged).
- Held-out at D:/dev/OpenAnthropicSeek/usf-heldout/p8/ (a second
  failing-store case for the events page, plus golden checks). Gates per
  docs/PROMPT_RULES.md.

## Affected
Milestone 4 follow-up only. Touches `usf/web/` (logging at swallow sites,
events 503). Reads `usf/logging.py`, `usf/correlation.py` (no edits). No
new dependencies. No ADR change. No protected-path edit.

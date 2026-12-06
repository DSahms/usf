# Slice 4.13 - Web split (Milestone 4 follow-up, P8)

Status: proposed - Date: 2026-12-06

Scope: move code only, no behavior change. `usf/web/app.py` (about 1280
lines) splits into routes `usf/web/routes/` (wizard.py, reads.py,
actions.py) and HTML body builders `usf/web/views/`. `create_app()` stays
in app.py. Route paths, methods, status codes, response text, and HTML
stay byte-identical: accept-16 through accept-32 pass with NO amendments.

## Context
One 1280-line file holds every route plus every HTML body builder, so
every future slice edits the same file and review load concentrates there.
The split is mechanical: each route handler and each `_body` helper moves
to its home module unchanged; shared helpers (`_steps`, `_render`,
`_payload`, `_provider_options`, `_provider_status`) move to one shared
module or stay importable from app.py. No logic change, no text change,
no new route, no removed route.

## Scope (in)
- New packages `usf/web/routes/` (`wizard.py`: /, /database, /models,
  /models/skip, /models/providers, /session/pin, /keys, /keys/base-url,
  /keys/test, /database/test, /database/secret, /roster, /roster/preset,
  /roster/save, /check, /check/probe, /check/finish; `reads.py`:
  /dashboard, /cells, /cells/{name}, /events, /costs, /costs/{project_id};
  `actions.py`: /approvals, /approvals/{artifact_id}/confirm,
  /approvals/override, /approvals/{artifact_id}, /invoke) and
  `usf/web/views/` (HTML body builders moved verbatim; new files only, no
  existing production file edited except app.py shrinking to imports plus
  `create_app()`).
- Limits: app.py ends under 300 lines; no new module over 450 lines.
- Byte-identity: the registered route table (path + methods) equals a
  snapshot taken from the current code; golden bodies of every GET route
  (seeded fake state, current code) compare byte for byte.
- ADR 0019 gates unchanged; no visual change of any kind.

## Scope (out)
- No behavior, text, status, route, dependency, interface, or frozen-test
  change. No logging change (slice 4.12 owns that). No single-source change
  (slice 4.14 owns that). Golden files live with the tests, never in
  served output.

## DB note (P7 lesson, Ruling 56)
- All new tests are DB-free with fakes. No `skipif`/`skip`/`xfail` in any
  frozen `accept-*/test_slice*.py`. Golden bodies are recorded from the
  current code with seeded fake state and stored with the tests.
  `tripwires skip-ban` must be clean over `acceptance/`.

## Acceptance
- New frozen tests in acceptance/accept-34/ (count in
  scripts/accept_manifest.json): golden bodies of every GET route from the
  current code compare byte for byte; route table (path + methods) equals
  the recorded snapshot; app.py under 300 lines; no module over 450 lines.
  Golden tests pass on current code; structural tests (line limits, route
  snapshot vs split code) fail before the build by design.
- Golden reference: each golden test passes against a throwaway reference
  first; the reference is reverted so only specs + frozen tests remain.
- Amendment: none to accept-16..33 (all keep passing unchanged).
- Held-out at D:/dev/OpenAnthropicSeek/usf-heldout/p8/ (a second set of
  golden checks). Gates per docs/PROMPT_RULES.md.

## Affected
Milestone 4 follow-up only. Touches `usf/web/` (new routes/ and views/
packages, slimmer app.py). No new dependencies. No ADR change. No
protected-path edit.

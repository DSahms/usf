# Slice 4.1 - Web shell (Milestone 4, runs alone per Ruling 35)

Status: approved by the user (A9) 2026-12-03 - Date: 2026-12-03

## Context
Milestone 4 (Administration GUI) is built before Milestone 3 (Ruling 38).
The web shell is new unproven infrastructure, so it runs alone as package
P1 (Ruling 35). ADR 0020 fixes the stack (FastAPI + Jinja2 + HTMX, no Node);
ADR 0019 and docs/UI_CONVENTIONS.md fix the look (Look A, Slate and Clay)
and the operator-input rules. Dependencies are staged and pinned in
pyproject.toml (fastapi, uvicorn, jinja2, httpx; playwright in dev).

## Scope (in)
- `usf/web` package: FastAPI app factory (`create_app`).
- Jinja2 base layout built from docs/UI_CONVENTIONS.md: 260px left step
  rail, main padding 48px 56px, panels 16px radius with 1px border,
  Georgia 400 headings, system-ui body, CSS custom properties for the
  twelve Look A tokens.
- `GET /health` returns JSON `{"status": "ok"}`.
- `GET /` renders the shell: the 5 step names (Database, Models, Keys,
  Roster, Check everything) and the line "Step N of 5 - Saved
  automatically".
- Loopback-only server: binds 127.0.0.1; any non-local client or a
  foreign Host header gets 403.
- Static htmx served locally from the app static folder (vendored
  htmx.min.js, no CDN, no network at runtime).
- `scripts/start_usf.cmd`: double-click launcher, starts the server on
  127.0.0.1 and opens the browser.
- No wizard logic yet (later 4.x slices own the steps).

## Scope (out)
- Any wizard step behavior, database writes, secrets handling beyond
  paste-only display, authentication beyond loopback + optional PIN
  (ADR 0019), WebSocket, background tasks.

## Acceptance
- Frozen tests in acceptance/accept-16/ (12 tests, in the repo
  acceptance convention), count recorded in scripts/accept_manifest.json.
- Held-out tests (Ruling 40) live outside the repo at
  D:\dev\OpenAnthropicSeek\usf-heldout\p1\ and run at close-out.
- Gates: package P1 close-out runs accept-16 (G1) plus ruff, format,
  mypy strict, unit tests, skip-ban, deferral, protected-path guard,
  report, caps, writable-paths checks per packages/p1.json.

## Affected
Milestone 4 only. No existing slice touched (new `usf/web`,
`scripts/start_usf.cmd`, `acceptance/accept-16`, vendored static files).

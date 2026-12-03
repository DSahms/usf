# ADR 0020 - Frontend: server-rendered FastAPI + Jinja2 + HTMX

Status: accepted - Date: 2026-12-01 - Approver: sole approver

## Context
D15 (master plan decision 15, recorded in the private usf-bible repository,
not in this repo) selected the original frontend approach. The approver has
superseded it: no React, no Next, no Node toolchain. Server rendering keeps
the whole stack in the existing Python toolchain and matches the pointer-
only operator surfaces required by ADR 0019.

## Decision
- Frontend is server-rendered FastAPI + Jinja2 templates + HTMX.
- No React, no Next, no Node toolchain.
- D15 is superseded by this ADR. D15 itself is not recorded in this repo
  (the master plan lives in usf-bible); this ADR is the repo-side pointer,
  the way ADR 0008 points at 0011.
- Slice 4.1 dependencies (FastAPI, Jinja2, uvicorn, httpx, Playwright,
  axe-core tooling) are approved in principle. pyproject.toml is NOT
  edited now; the slice 4.1 dispatch adds them through the normal guard.

## Consequences
- Milestone 4 slices build Jinja2 templates and HTMX partials, not a JS
  bundle.
- Accessibility gates (ADR 0019) apply to every rendered page.

## Affected slices / interfaces
Milestone 4 (Administration GUI), slice 4.1 first.

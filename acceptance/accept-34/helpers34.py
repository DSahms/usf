"""Shared helpers for slice 4.13 web-split acceptance (frozen)."""

from __future__ import annotations

import json
from typing import Any

from playwright.sync_api import Page

# Golden GET routes: (test suffix, path). Bodies recorded from the current
# code with seeded fake state and stored under golden/.
GOLDEN_ROUTES: tuple[tuple[str, str], ...] = (
    ("root", "/"),
    ("database", "/database"),
    ("models", "/models"),
    ("keys", "/keys"),
    ("roster", "/roster"),
    ("dashboard", "/dashboard"),
    ("cells", "/cells"),
    ("cell_detail", "/cells/zz-cell-analyst"),
    ("events", "/events"),
    ("check", "/check"),
    ("approvals", "/approvals"),
    ("approval_confirm", "/approvals/zz-artifact-1/confirm"),
    ("invoke", "/invoke"),
    ("costs", "/costs"),
)

# Route table snapshot from the current code: sorted (methods, path).
ROUTE_SNAPSHOT: tuple[tuple[tuple[str, ...], str], ...] = (
    (("GET",), "/"),
    (("GET",), "/approvals"),
    (("GET",), "/approvals/{artifact_id}/confirm"),
    (("GET",), "/cells"),
    (("GET",), "/cells/{name}"),
    (("GET",), "/check"),
    (("GET",), "/costs"),
    (("GET",), "/costs/{project_id}"),
    (("GET",), "/dashboard"),
    (("GET",), "/database"),
    (("GET",), "/events"),
    (("GET",), "/health"),
    (("GET",), "/invoke"),
    (("GET",), "/keys"),
    (("GET",), "/models"),
    (("GET",), "/roster"),
    (("POST",), "/approvals/override"),
    (("POST",), "/approvals/{artifact_id}"),
    (("POST",), "/check/finish"),
    (("POST",), "/check/probe"),
    (("POST",), "/database/secret"),
    (("POST",), "/database/test"),
    (("POST",), "/invoke"),
    (("POST",), "/keys/base-url"),
    (("POST",), "/keys/test"),
    (("POST",), "/models/providers"),
    (("POST",), "/models/skip"),
    (("POST",), "/roster/preset"),
    (("POST",), "/roster/save"),
    (("POST",), "/session/pin"),
)

# Structural limits for the split.
APP_MAX_LINES = 300
MODULE_MAX_LINES = 450


def axe_violations(page: Page, axe_source: str) -> list[dict[str, Any]]:
    page.add_script_tag(content=axe_source)
    raw = page.evaluate("() => axe.run(document).then(r => JSON.stringify(r.violations))")
    return list(json.loads(str(raw)))


def golden_name(suffix: str) -> str:
    return suffix + ".html"

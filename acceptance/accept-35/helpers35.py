"""Shared helpers for slice 4.14 single-source acceptance (frozen)."""

from __future__ import annotations

import json
from typing import Any

from playwright.sync_api import Page

# Plain-words trust-note marker strings (both files carry all of these).
TRUST_MARKERS = (
    "loopback only",
    "one shared admin",
    "anyone who can reach loopback is admin",
    "PIN gating",
    "NOT done here",
)


def axe_violations(page: Page, axe_source: str) -> list[dict[str, Any]]:
    page.add_script_tag(content=axe_source)
    raw = page.evaluate("() => axe.run(document).then(r => JSON.stringify(r.violations))")
    return list(json.loads(str(raw)))

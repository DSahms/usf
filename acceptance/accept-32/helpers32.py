"""Playwright helpers for slice 4.11 cost dashboard acceptance (frozen)."""

from __future__ import annotations

import json
from typing import Any

from playwright.sync_api import Page

EMPTY_COST_TEXT = "no cost records"


def axe_violations(page: Page, axe_source: str) -> list[dict[str, Any]]:
    page.add_script_tag(content=axe_source)
    raw = page.evaluate("() => axe.run(document).then(r => JSON.stringify(r.violations))")
    return list(json.loads(str(raw)))

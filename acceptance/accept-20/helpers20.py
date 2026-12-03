"""Playwright helpers for slices 4.5/4.6 acceptance (frozen, approver-owned)."""

from __future__ import annotations

import json
from typing import Any

from playwright.sync_api import Page

STEP_PATHS = ("/database", "/models")

PROVIDERS = ("FREE-LLM", "freeLLMAPI", "META")


def axe_violations(page: Page, axe_source: str) -> list[dict[str, Any]]:
    page.add_script_tag(content=axe_source)
    raw = page.evaluate("() => axe.run(document).then(r => JSON.stringify(r.violations))")
    return list(json.loads(str(raw)))

"""Playwright helpers for slice 4.1 acceptance (frozen, approver-owned)."""
from __future__ import annotations

import json
from typing import Any

from playwright.sync_api import Page

TOKENS = {
    "--bg": "#141413",
    "--sidebar": "#1c1b1a",
    "--panel": "#1f1e1d",
    "--border": "#3a3936",
    "--text": "#FAF9F5",
    "--muted": "#B0AEA5",
    "--accent": "#D97757",
    "--on-accent": "#141413",
    "--ok": "#8FC9A0",
    "--warn": "#E3B341",
    "--error": "#E2857A",
    "--focus": "#D97757",
}

STEP_NAMES = ("Database", "Models", "Keys", "Roster", "Check everything")


def axe_violations(page: Page, axe_source: str) -> list[dict[str, Any]]:
    page.add_script_tag(content=axe_source)
    raw = page.evaluate("() => axe.run(document).then(r => JSON.stringify(r.violations))")
    return list(json.loads(str(raw)))

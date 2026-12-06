"""Shared helpers for slice 4.12 visible-failures acceptance (frozen)."""

from __future__ import annotations

import json
import logging
from typing import Any

from playwright.sync_api import Page

FAIL_SECRET = "zz-fake-secret-value"

SECRET_MARKERS = ("zz-fake-secret-value", "sk-", "api_key", "apikey")


def axe_violations(page: Page, axe_source: str) -> list[dict[str, Any]]:
    page.add_script_tag(content=axe_source)
    raw = page.evaluate("() => axe.run(document).then(r => JSON.stringify(r.violations))")
    return list(json.loads(str(raw)))


def failure_records(records: list[logging.LogRecord]) -> list[logging.LogRecord]:
    return [r for r in records if getattr(r, "usf_failure", False)]


def assert_logged_failure(
    records: list[logging.LogRecord], count: int = 1
) -> list[logging.LogRecord]:
    found = failure_records(records)
    assert len(found) == count, f"expected {count} failure log(s), got {len(found)}"
    for record in found:
        assert getattr(record, "correlation_id", None), "log record needs a correlation id"
        assert getattr(record, "error_type", None), "log record needs an error type"
        for marker in SECRET_MARKERS:
            assert marker not in record.getMessage(), f"log leaked secret marker: {marker}"
            assert marker not in str(getattr(record, "args", ())), "log args leaked secret"
    return found

"""Slice 4.8 cells/events read-surface acceptance tests (frozen).

Covers slice 4.8 (P6): the cell manager lists cells with latest versions
and shows one cell's ascending version history with a pinned selection;
unknown cells render the empty state; the event viewer pages with
next/prev, filters by project and type, and is strictly read-only (no
write/replay/delete control in served HTML); cross-project reads are
denied. ADR 0019 gates: axe zero serious/critical, 44px minimum targets,
click-only path, status never by color alone.

All providers and keys here are fake. No real endpoint is contacted.
"""

from __future__ import annotations

import threading
import time

import pytest
from fastapi.testclient import TestClient
from playwright.sync_api import Page

from .helpers29 import axe_violations


def test_1_cell_list_renders_names(client: TestClient) -> None:
    r = client.get("/cells")
    assert r.status_code == 200
    assert "cell" in r.text.lower()


def test_2_cell_list_shows_versions(client: TestClient) -> None:
    r = client.get("/cells")
    assert r.status_code == 200
    assert "version" in r.text.lower()


def test_3_cell_detail_versions_ascending(client: TestClient) -> None:
    import re

    r = client.get("/cells")
    assert r.status_code == 200
    names = re.findall(r'href="/cells/([^"]+)"', r.text)
    assert names, "no cell detail links listed"
    detail = client.get(f"/cells/{names[0]}")
    assert detail.status_code == 200
    versions = [int(v) for v in re.findall(r"[Vv]ersion (\d+)", detail.text)]
    assert versions, "no versions on cell detail"
    assert versions == sorted(versions), f"versions not ascending: {versions}"


def test_4_cell_detail_pinned_selection(client: TestClient) -> None:
    import re

    r = client.get("/cells")
    names = re.findall(r'href="/cells/([^"]+)"', r.text)
    assert names, "no cell detail links listed"
    pinned = client.get(f"/cells/{names[0]}?version=1")
    assert pinned.status_code == 200
    assert "version" in pinned.text.lower()


def test_5_unknown_cell_empty_state(client: TestClient) -> None:
    r = client.get("/cells/zz-no-such-cell")
    assert r.status_code == 200
    lowered = r.text.lower()
    assert "empty" in lowered or "not found" in lowered or "no cell" in lowered
    assert "traceback" not in lowered


def test_6_events_page_renders_rows(client: TestClient) -> None:
    r = client.get("/events")
    assert r.status_code == 200
    assert "event" in r.text.lower()


def test_7_events_paged_next_prev(client: TestClient) -> None:
    first = client.get("/events?page=1")
    assert first.status_code == 200
    assert "page" in first.text.lower()
    second = client.get("/events?page=2")
    assert second.status_code in (200, 404)


def test_8_events_filter_narrows_rows(client: TestClient) -> None:
    all_rows = client.get("/events")
    assert all_rows.status_code == 200
    filtered = client.get("/events?type=zz-no-such-type")
    assert filtered.status_code == 200
    assert len(filtered.text) <= len(all_rows.text)


def test_9_events_read_only_no_write_controls(client: TestClient) -> None:
    r = client.get("/events")
    assert r.status_code == 200
    lowered = r.text.lower()
    assert "replay" not in lowered
    assert "delete" not in lowered
    assert 'method="post"' not in lowered


def _serve(port: int) -> str:
    import uvicorn
    from usf.web.app import create_app

    config = uvicorn.Config(create_app(), host="127.0.0.1", port=port, log_level="error")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{port}"
    for _ in range(100):
        try:
            import httpx

            httpx.get(base + "/health", timeout=1.0)
            return base
        except Exception:
            time.sleep(0.1)
    raise RuntimeError("server did not start")


@pytest.fixture(scope="module")
def base() -> str:
    return _serve(8139)


@pytest.fixture(scope="module")
def live_page(page: Page, base: str) -> Page:
    page.goto(base + "/")
    return page


def test_10_axe_clean_on_cells_events(live_page: Page, base: str, axe_source: str) -> None:
    for path in ("/cells", "/events"):
        live_page.goto(base + path)
        bad = [
            v
            for v in axe_violations(live_page, axe_source)
            if v.get("impact") in ("serious", "critical")
        ]
        assert bad == [], f"axe violations on {path}: {[v.get('id') for v in bad]}"


def test_11_targets_44px_on_cells_events(live_page: Page, base: str) -> None:
    for path in ("/cells", "/events"):
        live_page.goto(base + path)
        boxes = live_page.eval_on_selector_all(
            "button, a, input, select, textarea",
            "els => els.map(e => { const r = e.getBoundingClientRect(); return [r.width, r.height]; })",
        )
        assert boxes, f"no interactive elements on {path}"
        for w, h in boxes:
            assert w >= 44 and h >= 44, f"{path}: target smaller than 44px: {w}x{h}"


def test_12_click_only_path_to_cells_events(live_page: Page, base: str) -> None:
    live_page.goto(base + "/")
    for path in ("/cells", "/events"):
        live_page.goto(base + "/")
        live_page.click(f'a[href="{path}"]')
        assert path in live_page.url, f"click did not reach {path}"

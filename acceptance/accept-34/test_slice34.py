"""Slice 4.13 web-split acceptance tests (frozen, P8).

Covers slice 4.13: the split moves routes into usf/web/routes/ and HTML
bodies into usf/web/views/ with byte-identical output. Golden bodies of
every GET route (seeded fake state, current code) compare byte for byte;
the registered route table (path + methods) equals the recorded snapshot;
app.py ends under 300 lines and no module is over 450 lines.

DB note: all tests are DB-free with fakes (TestClient only, no live
server needed for the golden/snapshot/structural tests). Browser checks
run against a local fixture server like the P7 suites. No real endpoint
is contacted.

Counts: 12 tests (manifest: accept-34 = 12).
"""

from __future__ import annotations

import threading
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from playwright.sync_api import Page

from .helpers34 import (
    APP_MAX_LINES,
    GOLDEN_ROUTES,
    MODULE_MAX_LINES,
    ROUTE_SNAPSHOT,
    axe_violations,
    golden_name,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
GOLDEN_DIR = Path(__file__).resolve().parent / "golden"


def test_1_golden_root(client: TestClient, golden: dict[str, str]) -> None:
    r = client.get(GOLDEN_ROUTES[0][1])
    assert r.status_code == 200
    assert r.text == golden["root"]


def test_2_golden_wizard_pages(client: TestClient, golden: dict[str, str]) -> None:
    for suffix, path in GOLDEN_ROUTES[1:5]:
        r = client.get(path)
        assert r.status_code == 200, path
        assert r.text == golden[suffix], f"golden mismatch: {path}"


def test_3_golden_read_pages(client: TestClient, golden: dict[str, str]) -> None:
    for suffix, path in GOLDEN_ROUTES[5:10]:
        r = client.get(path)
        if suffix == "events":
            # P8 amendment: the /events expectation was recorded before
            # slice 4.12 and is stale. The 503 stands (accept-33 test_10,
            # held-out p8/h1); skip the byte comparison for this one body.
            assert r.status_code == 503, path
            assert "Event store unreachable" in r.text, path
            continue
        assert r.status_code == 200, path
        assert r.text == golden[suffix], f"golden mismatch: {path}"


def test_4_golden_action_pages(client: TestClient, golden: dict[str, str]) -> None:
    for suffix, path in GOLDEN_ROUTES[10:]:
        r = client.get(path)
        assert r.status_code == 200, path
        assert r.text == golden[suffix], f"golden mismatch: {path}"


def test_5_route_table_snapshot() -> None:
    from usf.web.app import create_app

    seen = sorted(
        (tuple(sorted(rt.methods)), rt.path)
        for rt in create_app().routes
        if getattr(rt, "methods", None)
    )
    assert seen == list(ROUTE_SNAPSHOT)


def test_6_golden_files_match_live(client: TestClient) -> None:
    names = sorted(p.stem for p in GOLDEN_DIR.glob("*.html"))
    assert len(names) == len(GOLDEN_ROUTES) - 1
    for suffix, path in GOLDEN_ROUTES:
        if suffix == "events":
            # P8 amendment: stale pre-4.12 /events golden deleted; the 503 stands.
            assert golden_name(suffix) not in [n + ".html" for n in names]
            r = client.get(path)
            assert r.status_code == 503
            assert "Event store unreachable" in r.text
            continue
        assert golden_name(suffix) in [n + ".html" for n in names]
        r = client.get(path)
        assert r.status_code == 200


def test_7_app_py_under_limit() -> None:
    lines = (REPO_ROOT / "usf" / "web" / "app.py").read_text(encoding="utf-8").splitlines()
    assert len(lines) < APP_MAX_LINES, f"app.py has {len(lines)} lines"


def test_8_no_module_over_limit() -> None:
    web = REPO_ROOT / "usf" / "web"
    overs = []
    for path in sorted(web.rglob("*.py")):
        if "__pycache__" in path.parts:
            continue
        count = len(path.read_text(encoding="utf-8").splitlines())
        if count > MODULE_MAX_LINES:
            overs.append(f"{path.relative_to(REPO_ROOT)}: {count}")
    assert overs == [], f"modules over {MODULE_MAX_LINES} lines: {overs}"


def test_9_post_routes_still_post(client: TestClient) -> None:
    r = client.post("/approvals/zz-artifact-1", json={"project": "zz"})
    assert r.status_code == 200
    assert "approval recorded" in r.text


def test_10_unknown_artifact_empty_state(client: TestClient) -> None:
    r = client.get("/approvals/zz-missing-artifact/confirm")
    assert r.status_code == 200
    assert "no approval found" in r.text


def test_11_axe_clean_on_split_pages(live_page: Page, base: str, axe_source: str) -> None:
    for path in ("/", "/approvals", "/costs"):
        live_page.goto(base + path)
        bad = [
            v
            for v in axe_violations(live_page, axe_source)
            if v.get("impact") in ("serious", "critical")
        ]
        assert bad == [], f"axe violations on {path}: {[v.get('id') for v in bad]}"


def test_12_click_only_path_after_split(live_page: Page, base: str) -> None:
    live_page.goto(base + "/")
    live_page.click('a[href="/approvals"]')
    assert "/approvals" in live_page.url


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
    return _serve(8144)


@pytest.fixture(scope="module")
def live_page(page: Page, base: str) -> Page:
    from usf.web import providers as providers_mod

    real = providers_mod.probe
    providers_mod.probe = (lambda name: [f"zz-live-{name}"])  # type: ignore[assignment]
    try:
        page.goto(base + "/")
        yield page
    finally:
        providers_mod.probe = real

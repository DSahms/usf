"""Slice 4.12 visible-failures acceptance tests (frozen, P8).

Covers slice 4.12: every swallow site in usf/web/ logs one structured
failure record (correlation id + error type, no secret text), and the
events page returns 503 with the words "Event store unreachable" when the
store raises. The healthy events page is unchanged (200, seeded row).

DB note: all tests are DB-free with fakes. Failure paths are injected by
monkeypatching (a failing fake store/gateway/probe), never by requiring a
live database. No real endpoint is contacted.

Counts: 12 tests (manifest: accept-33 = 12).
"""

from __future__ import annotations

import logging
import threading
import time

import pytest
from fastapi.testclient import TestClient
from playwright.sync_api import Page

from .helpers33 import FAIL_SECRET, assert_logged_failure, axe_violations

SEED_PROJECT = "00000000-0000-0000-0000-000000000001"
UNREACHABLE_TEXT = "Event store unreachable"


def test_1_payload_json_fallback_logs(monkeypatch: pytest.MonkeyPatch) -> None:
    from fastapi import Request

    from usf.web import app as app_mod

    _ = app_mod

    async def boom(self: Request) -> bytes:
        raise RuntimeError("zz-bad-body")

    async def boom_form(self: Request) -> object:
        raise RuntimeError("zz-bad-form")

    monkeypatch.setattr(Request, "json", boom)
    monkeypatch.setattr(Request, "form", boom_form)
    records: list[logging.LogRecord] = []
    handler = _capture(monkeypatch, records)
    try:
        import asyncio

        scope = {"type": "http", "method": "POST", "headers": []}
        request = Request(scope)
        out = asyncio.get_event_loop_policy().new_event_loop().run_until_complete(
            app_mod._payload(request)
        )
    finally:
        logging.getLogger().removeHandler(handler)
    assert out == {}
    # Both fallbacks fire (JSON body then form fields): two failure logs.
    assert_logged_failure(records, count=2)


def test_2_session_pin_json_fallback_logs(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
    log_records: list[logging.LogRecord],
) -> None:
    from fastapi import Request

    async def boom(self: Request) -> object:
        raise RuntimeError("zz-bad-pin-body")

    monkeypatch.setattr(Request, "json", boom)
    r = client.post("/session/pin", json={"pin": "1234"})
    assert r.status_code in (200, 400, 401)
    assert_logged_failure(log_records)


def test_3_test_key_probe_failure_logs(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
    log_records: list[logging.LogRecord],
) -> None:
    from usf.web import providers as providers_mod

    def boom(name: str) -> list[str]:
        raise ConnectionError(f"zz-probe-down {FAIL_SECRET}")

    monkeypatch.setattr(providers_mod, "probe", boom)
    r = client.post("/keys/test", json={"provider": "FREE-LLM"})
    assert r.status_code == 400
    assert_logged_failure(log_records)


def test_4_check_probe_failure_logs(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
    log_records: list[logging.LogRecord],
) -> None:
    from usf.web import providers as providers_mod

    def boom(name: str) -> list[str]:
        raise ConnectionError("zz-check-probe-down")

    monkeypatch.setattr(providers_mod, "probe", boom)
    r = client.post("/check/probe")
    assert r.status_code == 200
    # One failure log per provider in the registry (three providers).
    assert_logged_failure(log_records, count=3)


def test_5_probe_rows_failure_logs(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
    log_records: list[logging.LogRecord],
) -> None:
    from usf.web import providers as providers_mod

    def boom(name: str) -> list[str]:
        raise TimeoutError("zz-rows-probe-down")

    monkeypatch.setattr(providers_mod, "probe", boom)
    r = client.get("/check")
    assert r.status_code == 200
    # Database probe ok plus one failure log per provider (three providers).
    assert_logged_failure(log_records, count=3)


def test_6_roster_models_fallback_logs(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
    log_records: list[logging.LogRecord],
) -> None:
    from usf.web import providers as providers_mod

    def boom(name: str, transport: object = None) -> list[str]:
        raise ConnectionError("zz-models-down")

    monkeypatch.setattr(providers_mod, "list_models", boom)
    r = client.get("/roster")
    assert r.status_code == 200
    assert_logged_failure(log_records)


def test_7_list_models_endpoint_failure_logs(
    monkeypatch: pytest.MonkeyPatch, log_records: list[logging.LogRecord]
) -> None:
    import httpx

    from usf.web import providers as providers_mod

    real_client = httpx.Client

    class _BoomClient:
        def __init__(self, *args: object, **kwargs: object) -> None:
            raise ConnectionError(f"zz-endpoint-down {FAIL_SECRET}")

    monkeypatch.setattr(httpx, "Client", _BoomClient)
    out = providers_mod.list_models("FREE-LLM")
    assert out == ["auto:coding"]
    _ = real_client
    assert_logged_failure(log_records)


def test_8_write_audit_import_failure_logs(
    monkeypatch: pytest.MonkeyPatch, log_records: list[logging.LogRecord]
) -> None:
    import sys

    from usf.web import app as app_mod

    monkeypatch.setitem(sys.modules, "usf.storage.db", None)
    app_mod._write_p7_audit("approval.recorded", "administrator", "zz-x")
    assert_logged_failure(log_records)


def test_9_write_audit_write_failure_logs(
    monkeypatch: pytest.MonkeyPatch, log_records: list[logging.LogRecord]
) -> None:
    from usf.storage import db as db_mod
    from usf.web import app as app_mod

    class _BoomSession:
        def __enter__(self) -> "_BoomSession":
            return self

        def __exit__(self, *args: object) -> None:
            return None

        def add(self, *args: object, **kwargs: object) -> None:
            raise RuntimeError("zz-audit-write-down")

    class _BoomMaker:
        def __call__(self) -> _BoomSession:
            return _BoomSession()

    monkeypatch.setattr(db_mod, "get_sessionmaker", lambda: _BoomMaker())
    app_mod._write_p7_audit("approval.recorded", "administrator", "zz-x")
    assert_logged_failure(log_records)


def test_10_events_store_failure_is_503(
    client: TestClient, log_records: list[logging.LogRecord]
) -> None:
    from usf.storage import db as db_mod

    def boom() -> object:
        raise ConnectionError("zz-event-store-down")

    db_mod.get_sessionmaker = boom  # type: ignore[method-assign]
    try:
        r = client.get("/events")
    finally:
        import importlib

        importlib.reload(db_mod)
    assert r.status_code == 503
    assert UNREACHABLE_TEXT in r.text
    assert_logged_failure(log_records)


def test_11_healthy_events_page_unchanged(client: TestClient) -> None:
    r = client.get("/events")
    assert r.status_code == 200
    assert "setup.complete" in r.text


def test_12_axe_clean_on_events(live_page: Page, base: str, axe_source: str) -> None:
    live_page.goto(base + "/events")
    bad = [
        v
        for v in axe_violations(live_page, axe_source)
        if v.get("impact") in ("serious", "critical")
    ]
    assert bad == [], f"axe violations: {[v.get('id') for v in bad]}"


def _capture(
    monkeypatch: pytest.MonkeyPatch, records: list[logging.LogRecord]
) -> logging.Handler:
    import logging as _logging

    class _H(_logging.Handler):
        def emit(self, record: _logging.LogRecord) -> None:
            records.append(record)

    handler = _H()
    root = _logging.getLogger()
    monkeypatch.setattr(root, "handlers", [handler])
    monkeypatch.setattr(root, "level", _logging.DEBUG)
    return handler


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
    return _serve(8143)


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

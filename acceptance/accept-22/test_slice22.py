"""Slice 4.0 call-path acceptance tests - gateway base_url (frozen).

Covers slice 4.0 (re-split P4): AgentConfig.base_url flows into the provider call
in LiteLLMGateway.complete; absent base_url falls back to the environment; the key
comes only from api_key_ref; error contexts carry no key or base-URL secrets; the
GUI dropdown still defaults to FREE-LLM with a pastable base URL and per-provider
skip. ADR 0019 gates: axe zero serious/critical, 44px minimum targets, click-only
path, status never by color alone.

All providers and keys here are fake. No real endpoint is contacted.
"""

from __future__ import annotations

import threading
import time

import pytest
from fastapi.testclient import TestClient
from playwright.sync_api import Page

from .helpers22 import NOT_RUNNING_MESSAGE, PROVIDERS, axe_violations


def test_1_base_url_passed_to_completion_fn() -> None:
    from usf.gateway.litellm_adapter import LiteLLMGateway
    from usf.gateway.protocol import GatewayRequest

    seen: dict[str, object] = {}

    def fake_completion(**kwargs: object) -> dict[str, object]:
        seen.update(kwargs)
        return {
            "choices": [{"message": {"content": "hi"}}],
            "usage": {"prompt_tokens": 1, "completion_tokens": 1},
        }

    gw = LiteLLMGateway(
        completion_fn=fake_completion,  # type: ignore[arg-type]
        api_key_resolver=lambda ref: "zz-fake-key",
    )
    req = GatewayRequest(
        model="auto:coding",
        system_prompt="s",
        user_prompt="u",
        api_key_ref="ZZ_FAKE_REF",
        max_tokens=8,
    )
    gw.complete(req, base_url="http://127.0.0.1:4000/v1")
    assert seen.get("base_url") == "http://127.0.0.1:4000/v1" or seen.get("api_base") == (
        "http://127.0.0.1:4000/v1"
    ), f"base URL not passed to completion fn: {sorted(seen)}"


def test_2_absent_base_url_falls_back_to_environment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from usf.gateway.litellm_adapter import LiteLLMGateway
    from usf.gateway.protocol import GatewayRequest

    monkeypatch.setenv("FREE_LLM_BASE_URL", "http://127.0.0.1:4000/v1")
    seen: dict[str, object] = {}

    def fake_completion(**kwargs: object) -> dict[str, object]:
        seen.update(kwargs)
        return {
            "choices": [{"message": {"content": "hi"}}],
            "usage": {"prompt_tokens": 1, "completion_tokens": 1},
        }

    gw = LiteLLMGateway(
        completion_fn=fake_completion,  # type: ignore[arg-type]
        api_key_resolver=lambda ref: "zz-fake-key",
    )
    req = GatewayRequest(
        model="auto:coding",
        system_prompt="s",
        user_prompt="u",
        api_key_ref="ZZ_FAKE_REF",
        max_tokens=8,
    )
    gw.complete(req)
    assert (
        seen.get("base_url") == "http://127.0.0.1:4000/v1"
        or seen.get("api_base") == "http://127.0.0.1:4000/v1"
    ), f"env fallback base URL not passed: {sorted(seen)}"


def test_3_key_resolved_only_from_api_key_ref() -> None:
    from usf.gateway.litellm_adapter import LiteLLMGateway
    from usf.gateway.protocol import GatewayRequest

    used_refs: list[str] = []

    def fake_completion(**kwargs: object) -> dict[str, object]:
        assert "zz-fake-key" not in str(kwargs.get("base_url", "")), "key leaked into base URL"
        return {
            "choices": [{"message": {"content": "hi"}}],
            "usage": {"prompt_tokens": 1, "completion_tokens": 1},
        }

    def resolver(ref: str) -> str:
        used_refs.append(ref)
        return "zz-fake-key"

    gw = LiteLLMGateway(completion_fn=fake_completion, api_key_resolver=resolver)  # type: ignore[arg-type]
    req = GatewayRequest(
        model="auto:coding",
        system_prompt="s",
        user_prompt="u",
        api_key_ref="ZZ_FAKE_REF",
        max_tokens=8,
    )
    gw.complete(req, base_url="http://127.0.0.1:4000/v1")
    assert used_refs == ["ZZ_FAKE_REF"]


def test_4_error_contexts_carry_no_secrets() -> None:
    from usf.domain.errors import MissingApiKey
    from usf.gateway.litellm_adapter import LiteLLMGateway
    from usf.gateway.protocol import GatewayRequest

    gw = LiteLLMGateway(
        completion_fn=lambda **kwargs: {  # type: ignore[return-value]
            "choices": [{"message": {"content": "hi"}}],
            "usage": {"prompt_tokens": 1, "completion_tokens": 1},
        },
        api_key_resolver=lambda ref: "",
    )
    req = GatewayRequest(
        model="auto:coding",
        system_prompt="s",
        user_prompt="u",
        api_key_ref="ZZ_FAKE_REF",
        max_tokens=8,
    )
    try:
        gw.complete(req, base_url="http://127.0.0.1:4000/v1")
    except MissingApiKey as exc:
        assert exc.code == "missing_api_key"
        assert "zz-fake" not in str(exc.context).lower()
        assert "4000" not in str(exc.context)
    else:  # pragma: no cover - fail loudly, never pass vacuously
        raise AssertionError("expected MissingApiKey")


def test_5_dropdown_defaults_free_llm_with_pastable_base_url(client: TestClient) -> None:
    r = client.get("/models")
    assert r.status_code == 200
    assert "FREE-LLM" in r.text
    assert "data-selected" in r.text or "selected" in r.text.lower()
    assert "base_url" in r.text.lower() or "base-url" in r.text.lower()
    assert 'type="password"' not in r.text


def test_6_providers_skippable(client: TestClient) -> None:
    r = client.get("/models")
    assert r.status_code == 200
    assert "skip" in r.text.lower()


def test_7_not_running_message_preserved() -> None:
    from usf.web.providers import check_text

    assert NOT_RUNNING_MESSAGE in check_text("FREE-LLM", reachable=False)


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
    return _serve(8132)


@pytest.fixture(scope="module")
def live_page(page: Page, base: str) -> Page:
    page.goto(base + "/")
    return page


def test_8_click_only_path_models(live_page: Page, base: str) -> None:
    live_page.goto(base + "/")
    live_page.click('a[href="/models"]')
    assert "/models" in live_page.url


def test_9_axe_and_targets_on_models(live_page: Page, base: str, axe_source: str) -> None:
    live_page.goto(base + "/models")
    bad = [
        v
        for v in axe_violations(live_page, axe_source)
        if v.get("impact") in ("serious", "critical")
    ]
    assert bad == [], f"axe violations: {[v.get('id') for v in bad]}"
    boxes = live_page.eval_on_selector_all(
        "button, a, input, select, textarea",
        "els => els.map(e => { const r = e.getBoundingClientRect(); return [r.width, r.height]; })",
    )
    assert boxes, "no interactive elements found"
    for w, h in boxes:
        assert w >= 44 and h >= 44, f"target smaller than 44px: {w}x{h}"


def test_10_status_words_have_text(client: TestClient) -> None:
    r = client.get("/models")
    assert r.status_code == 200
    assert "status-word" in r.text or "status" in r.text
    assert "PROVIDERS" in r.text or "FREE-LLM" in r.text

"""Slice 7.5 unit tests — FakeGateway (pure, no database)."""

from __future__ import annotations

from usf.gateway.fake import FakeGateway, ModelResponse


def test_call_returns_last_user_message() -> None:
    gw = FakeGateway()
    resp = gw.call(
        messages=[
            {"role": "system", "content": "sys"},
            {"role": "user", "content": "first"},
            {"role": "assistant", "content": "reply"},
            {"role": "user", "content": "second"},
        ]
    )
    assert isinstance(resp, ModelResponse)
    assert resp.content == "second"


def test_call_is_deterministic() -> None:
    gw = FakeGateway()
    r1 = gw.call(messages=[{"role": "user", "content": "hi"}])
    r2 = gw.call(messages=[{"role": "user", "content": "hi"}])
    assert r1.content == r2.content == "hi"


def test_call_with_no_user_message_returns_empty() -> None:
    gw = FakeGateway()
    resp = gw.call(messages=[{"role": "system", "content": "sys"}])
    assert resp.content == ""
    assert resp.provider_ref == "fake"

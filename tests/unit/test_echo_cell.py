"""Slice 7.5 unit tests — EchoCell (pure, no database)."""

from __future__ import annotations

from usf.cells.echo import EchoCell


def test_invoke_returns_input_unchanged() -> None:
    assert EchoCell().invoke(b"abc") == b"abc"


def test_invoke_handles_empty() -> None:
    assert EchoCell().invoke(b"") == b""


def test_invoke_preserves_binary_payload() -> None:
    payload = b"line1\nline2\n\x00\xff"
    assert EchoCell().invoke(payload) == payload

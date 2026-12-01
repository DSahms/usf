"""Slice 1 unit tests — correlation IDs."""

from __future__ import annotations

import re
import uuid

import pytest

from usf.correlation import bind, current, new_correlation_id


def test_new_correlation_id_is_uuidv7() -> None:
    cid = new_correlation_id()
    parsed = uuid.UUID(cid)
    assert parsed.version == 7
    assert re.fullmatch(r"[0-9a-f-]{36}", cid) is not None


def test_new_correlation_ids_unique() -> None:
    assert new_correlation_id() != new_correlation_id()


def test_current_unbound_is_none() -> None:
    assert current() is None


def test_bind_sets_and_restores() -> None:
    cid = new_correlation_id()
    with bind(cid):
        assert current() == cid
    assert current() is None


def test_bind_nests() -> None:
    outer = new_correlation_id()
    inner = new_correlation_id()
    with bind(outer):
        assert current() == outer
        with bind(inner):
            assert current() == inner
        assert current() == outer
    assert current() is None


def test_bind_restores_on_exception() -> None:
    cid = new_correlation_id()
    with pytest.raises(RuntimeError, match="boom"), bind(cid):
        raise RuntimeError("boom")
    assert current() is None

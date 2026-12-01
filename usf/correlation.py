"""Correlation ID creation and propagation."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar

import uuid6

_correlation_id: ContextVar[str | None] = ContextVar("usf_correlation_id", default=None)


def new_correlation_id() -> str:
    """Create a new UUIDv7 correlation ID."""
    return str(uuid6.uuid7())


@contextmanager
def bind(cid: str) -> Iterator[None]:
    """Bind ``cid`` as the current correlation ID for the enclosed scope."""
    token = _correlation_id.set(cid)
    try:
        yield
    finally:
        _correlation_id.reset(token)


def current() -> str | None:
    """Return the current correlation ID, or ``None`` when unbound."""
    return _correlation_id.get()

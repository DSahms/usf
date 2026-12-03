"""Span helper (Slice 14)."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from opentelemetry.trace import Status, StatusCode

from usf.telemetry import setup as _setup


@contextmanager
def span(name: str, attributes: dict[str, object] | None = None) -> Iterator[object]:
    """Start an OTEL span via the current tracer; yields the span object.

    On exception inside the with-block, sets span status to ERROR,
    records the exception, and re-raises.
    """
    attrs: dict[str, Any] = dict(attributes) if attributes is not None else {}
    with _setup._TRACER.start_as_current_span(name, attributes=attrs) as current:
        try:
            yield current
        except Exception as exc:
            current.set_status(Status(StatusCode.ERROR))
            current.record_exception(exc)
            raise

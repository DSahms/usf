"""Cost counter (Slice 14)."""

from __future__ import annotations

from opentelemetry.metrics import Counter, Meter

from usf.telemetry import setup as _setup

_counter: Counter | None = None
_counter_meter: Meter | None = None


def record_cost(
    *,
    project_id: str,
    invocation_id: str,
    cell: str,
    agent: str,
    model: str,
    cost_usd: float,
) -> None:
    """Increment the usf.cost_usd counter (unit=USD) with the named attributes."""
    global _counter, _counter_meter
    meter = _setup._METER
    if _counter is None or _counter_meter is not meter:
        _counter = meter.create_counter(
            "usf.cost_usd",
            unit="USD",
            description="Cost of a single gateway call.",
        )
        _counter_meter = meter
    _counter.add(
        cost_usd,
        {
            "project_id": project_id,
            "invocation_id": invocation_id,
            "cell": cell,
            "agent": agent,
            "model": model,
        },
    )

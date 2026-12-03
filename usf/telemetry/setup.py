"""OTEL provider installation (Slice 14). No exporter by default."""

from __future__ import annotations

from opentelemetry import metrics, trace
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.trace import TracerProvider

_tracer_provider: trace.TracerProvider | None = None
_meter_provider: metrics.MeterProvider | None = None

_TRACER: trace.Tracer = trace.get_tracer("usf")
_METER: metrics.Meter = metrics.get_meter("usf")


def configure_telemetry(
    tracer_provider: TracerProvider | None = None,
    meter_provider: MeterProvider | None = None,
) -> None:
    """Install (or replace) global providers. None = no-op provider.

    Idempotent-free: every call replaces whatever was installed.
    """
    global _TRACER, _METER, _tracer_provider, _meter_provider
    _tracer_provider = (
        tracer_provider if tracer_provider is not None else trace.NoOpTracerProvider()
    )
    _TRACER = _tracer_provider.get_tracer("usf")
    _meter_provider = meter_provider if meter_provider is not None else metrics.NoOpMeterProvider()
    _METER = _meter_provider.get_meter("usf")

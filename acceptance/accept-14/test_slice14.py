"""Frozen acceptance tests for slice 14: observability (Ruling 30)."""
from __future__ import annotations

import pytest

from helpers14 import EchoGateway, make_invocation, price_table


def test_telemetry_package_surface():
    import usf.telemetry as t
    assert callable(t.configure_telemetry)
    assert callable(t.span)
    assert callable(t.record_cost)


def test_span_is_context_manager_noop_before_configure():
    from usf.telemetry import configure_telemetry, span
    configure_telemetry(None, None)
    with span("test.noop", {"k": "v"}) as s:
        assert s is not None


def test_record_cost_noop_before_configure():
    from usf.telemetry import configure_telemetry, record_cost
    configure_telemetry(None, None)
    record_cost(
        project_id="p", invocation_id="i", cell="c", agent="a",
        model="m", cost_usd=0.01,
    )


def _span_exporter():
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import SimpleSpanProcessor
    from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
    exp = InMemorySpanExporter()
    prov = TracerProvider()
    prov.add_span_processor(SimpleSpanProcessor(exp))
    return exp, prov


def _metric_reader():
    from opentelemetry.sdk.metrics import MeterProvider
    from opentelemetry.sdk.metrics.export import InMemoryMetricReader
    reader = InMemoryMetricReader()
    prov = MeterProvider(metric_readers=[reader])
    return reader, prov


def test_configure_replaces_providers():
    from usf.telemetry import configure_telemetry, span
    e1, p1 = _span_exporter()
    configure_telemetry(p1, None)
    with span("t.one", {}):
        pass
    assert len(e1.get_finished_spans()) == 1
    e2, p2 = _span_exporter()
    configure_telemetry(p2, None)
    with span("t.two", {}):
        pass
    assert len(e2.get_finished_spans()) == 1
    assert len(e1.get_finished_spans()) == 1


def test_span_attributes_flow_to_exporter():
    from usf.telemetry import configure_telemetry, span
    exp, prov = _span_exporter()
    configure_telemetry(prov, None)
    with span("t.attrs", {"a": "1", "b": "2"}):
        pass
    (sp,) = exp.get_finished_spans()
    assert sp.name == "t.attrs"
    assert sp.attributes["a"] == "1"
    assert sp.attributes["b"] == "2"


def test_executor_emits_executor_execute_span(ns, session, world):
    from usf.telemetry import configure_telemetry
    exp, prov = _span_exporter()
    configure_telemetry(prov, None)
    ex = ns.ex.PgExecutor(session=session, gateway=EchoGateway(), prices=price_table(ns))
    inv = make_invocation(ns, world)
    r = ex.execute(inv)
    assert r.error is None and r.artifact_id is not None
    spans = [s for s in exp.get_finished_spans() if s.name == "executor.execute"]
    assert len(spans) == 1
    attrs = dict(spans[0].attributes)
    assert attrs["project_id"] == str(inv.project_id)
    assert attrs["invocation_id"] == str(inv.invocation_id)
    assert attrs["cell"] == world.cell
    assert attrs["agent"] == world.agent


def test_executor_emits_cost_counter(ns, session, world):
    from usf.telemetry import configure_telemetry
    reader, prov = _metric_reader()
    configure_telemetry(None, prov)
    ex = ns.ex.PgExecutor(session=session, gateway=EchoGateway(), prices=price_table(ns))
    inv = make_invocation(ns, world)
    r = ex.execute(inv)
    assert r.error is None
    data = reader.get_metrics_data()
    counters = []
    for rm in data.resource_metrics:
        for sm in rm.scope_metrics:
            for m in sm.metrics:
                if m.name == "usf.cost_usd":
                    counters.append(m)
    assert counters, "usf.cost_usd metric not emitted"
    dpts = list(counters[0].data.data_points)
    assert dpts
    total = sum(float(dp.value) for dp in dpts)
    assert total > 0


def test_cli_version_command_still_works():
    from click.testing import CliRunner
    from usf.cli.main import app
    r = CliRunner().invoke(app, ["version"])
    assert r.exit_code == 0
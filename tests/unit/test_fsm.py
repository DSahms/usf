"""Slice 4 unit tests — phase enum, transition table loading, try_transition."""

from __future__ import annotations

from pathlib import Path

import pytest

from usf.domain.errors import InvalidTransition, UnknownTransition
from usf.domain.fsm import TransitionContext, load_transitions, try_transition
from usf.domain.phases import Phase

REPO_ROOT = Path(__file__).resolve().parents[2]
TRANSITIONS_PATH = REPO_ROOT / "transitions.yaml"


def test_phase_values_cover_all_groups() -> None:
    assert [p.value for p in (Phase.INTAKE, Phase.ANALYSIS, Phase.SPEC_DRAFT)] == [
        "intake",
        "analysis",
        "spec_draft",
    ]
    assert Phase.SPECIFICATION_APPROVAL.value == "specification_approval"
    inactive = {
        Phase.PLANNING,
        Phase.ARCHITECTURE,
        Phase.PRODUCTION,
        Phase.INTEGRATION_QC,
        Phase.DOCUMENTATION_PACKAGING,
        Phase.DELIVERY,
        Phase.CUSTOMER_ACCEPTANCE,
        Phase.PAYMENT_CLOSURE,
    }
    assert len(inactive) == 8
    assert Phase.PAUSED.value == "paused"
    assert Phase.FAILED.value == "failed"
    assert Phase.COMPLETED.value == "completed"


def test_phase_round_trips_from_value() -> None:
    for value in ("intake", "analysis", "spec_draft", "specification_approval", "paused"):
        assert Phase(value).value == value


def test_load_transitions_counts_and_terminal() -> None:
    table = load_transitions(TRANSITIONS_PATH)
    assert len(table.active_transitions) == 3
    assert len(table.exception_transitions) == 5
    assert table.terminal_phase == Phase.SPECIFICATION_APPROVAL
    assert all(not t.is_exception for t in table.active_transitions)
    assert all(t.is_exception for t in table.exception_transitions)


def test_find_matches_exact_and_wildcard() -> None:
    table = load_transitions(TRANSITIONS_PATH)
    found = table.find(Phase.INTAKE, "intake_to_analysis")
    assert found is not None and found.from_phase == Phase.INTAKE
    assert table.find(Phase.ANALYSIS, "intake_to_analysis") is None
    wildcard = table.find(Phase.ANALYSIS, "any_to_paused")
    assert wildcard is not None and wildcard.from_phase == Phase.ANY
    assert table.find(Phase.INTAKE, "no_such_id") is None


def test_active_transition_succeeds_with_guards() -> None:
    table = load_transitions(TRANSITIONS_PATH)
    ctx = TransitionContext(
        actor_role="operator",
        guard_results={"intake_artifact_admitted": True},
    )
    result = try_transition(table, Phase.INTAKE, "intake_to_analysis", ctx)
    assert result.ok is True
    assert result.new_phase == Phase.ANALYSIS
    assert result.reason_code is None


def test_unknown_id_reports_unknown_transition() -> None:
    table = load_transitions(TRANSITIONS_PATH)
    result = try_transition(table, Phase.INTAKE, "missing_id", TransitionContext())
    assert result.ok is False
    assert result.new_phase is None
    assert result.reason_code == "unknown_transition"
    assert UnknownTransition.code == "unknown_transition"


def test_wrong_from_reports_invalid_transition() -> None:
    table = load_transitions(TRANSITIONS_PATH)
    ctx = TransitionContext(actor_role="administrator", guard_results={"x": True})
    result = try_transition(table, Phase.INTAKE, "analysis_to_spec_draft", ctx)
    assert result.ok is False
    assert result.new_phase is None
    assert result.reason_code == "invalid_transition"
    assert InvalidTransition.code == "invalid_transition"


def test_terminal_rejects_even_exception() -> None:
    table = load_transitions(TRANSITIONS_PATH)
    result = try_transition(
        table, Phase.SPECIFICATION_APPROVAL, "any_to_paused", TransitionContext()
    )
    assert result.ok is False
    assert result.reason_code == "invalid_transition"


def test_previous_phase_target_resolves_to_none_ok(tmp_path: Path) -> None:
    text = TRANSITIONS_PATH.read_text(encoding="utf-8-sig")
    minimal = tmp_path / "transitions.yaml"
    minimal.write_text(text, encoding="utf-8")
    table = load_transitions(minimal)
    ctx = TransitionContext(actor_role="administrator")
    result = try_transition(table, Phase.PAUSED, "paused_to_previous", ctx)
    assert result.ok is True
    assert result.new_phase is None
    assert result.reason_code is None


def test_malformed_yaml_raises_value_error(tmp_path: Path) -> None:
    bad = tmp_path / "transitions.yaml"
    bad.write_text("not: [balanced\n  - orphan\n", encoding="utf-8")
    with pytest.raises(ValueError):
        load_transitions(bad)

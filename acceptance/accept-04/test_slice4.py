"""Slice 4 acceptance tests — domain FSM, transitions as data, guards."""
from __future__ import annotations
from pathlib import Path
import pytest


def _table(path: Path):
    from usf.domain.fsm import load_transitions
    return load_transitions(path)


def _ctx(**kwargs):
    from usf.domain.fsm import TransitionContext
    return TransitionContext(**kwargs)


# -------- test 1: every illegal transition rejected --------
ILLEGAL_CASES = [
    ("intake",                 "analysis_to_spec_draft"),
    ("intake",                 "spec_draft_to_specification_approval"),
    ("analysis",               "intake_to_analysis"),
    ("analysis",               "spec_draft_to_specification_approval"),
    ("spec_draft",             "intake_to_analysis"),
    ("spec_draft",             "analysis_to_spec_draft"),
    ("specification_approval", "intake_to_analysis"),
    ("specification_approval", "analysis_to_spec_draft"),
    ("specification_approval", "spec_draft_to_specification_approval"),
    ("intake",                 "nonexistent_transition_id"),
]


@pytest.mark.parametrize("phase,transition_id", ILLEGAL_CASES)
def test_1_every_illegal_transition_rejected(transitions_path: Path, phase: str, transition_id: str) -> None:
    from usf.domain.phases import Phase
    from usf.domain.fsm import try_transition

    table = _table(transitions_path)
    p = Phase(phase)
    result = try_transition(table, p, transition_id, _ctx(actor_role="administrator"))
    assert result.ok is False, f"{phase} -> {transition_id} should be rejected but ok=True"
    assert result.new_phase is None
    assert result.reason_code in ("invalid_transition", "unknown_transition"), \
        f"unexpected reason_code {result.reason_code}"


# -------- test 2: every active transition reachable --------
def test_2_every_active_transition_reachable(transitions_path: Path) -> None:
    from usf.domain.fsm import try_transition

    table = _table(transitions_path)
    assert len(table.active_transitions) >= 3, "expected at least 3 active transitions in transitions.yaml"
    for t in table.active_transitions:
        guard_results = {g: True for g in t.requires}
        ctx = _ctx(actor_role="administrator", guard_results=guard_results)
        result = try_transition(table, t.from_phase, t.id, ctx)
        assert result.ok is True, f"active transition {t.id} from {t.from_phase} not reachable: {result.reason_code}"
        assert result.new_phase == t.to_phase


# -------- test 3: exception transitions from any live phase --------
LIVE_PHASES = ["intake", "analysis", "spec_draft", "specification_approval"]
EXCEPTION_IDS = ["any_to_paused", "any_to_escalated", "any_to_failed"]


@pytest.mark.parametrize("phase", LIVE_PHASES)
@pytest.mark.parametrize("exc_id", EXCEPTION_IDS)
def test_3_exception_transitions_from_any_live_phase(
    transitions_path: Path, phase: str, exc_id: str
) -> None:
    from usf.domain.phases import Phase
    from usf.domain.fsm import try_transition

    table = _table(transitions_path)
    p = Phase(phase)

    # Terminal phase rejects everything, including exception transitions.
    from usf.domain.phases import Phase as P
    if p == P.SPECIFICATION_APPROVAL:
        result = try_transition(table, p, exc_id, _ctx())
        assert result.ok is False, f"terminal phase {phase} should not accept {exc_id}"
        return

    # Non-terminal accepts exception transitions.
    result = try_transition(table, p, exc_id, _ctx())
    assert result.ok is True, f"{exc_id} from {phase} should work: {result.reason_code}"


# -------- test 4: actor_role_administrator guard --------
def test_4_guard_actor_role_enforced(transitions_path: Path) -> None:
    from usf.domain.phases import Phase
    from usf.domain.fsm import try_transition

    table = _table(transitions_path)
    guard_results = {"spec_draft_artifact_exists": True}

    # Non-admin rejected
    result = try_transition(
        table, Phase.SPEC_DRAFT, "spec_draft_to_specification_approval",
        _ctx(actor_role="operator", guard_results=guard_results),
    )
    assert result.ok is False
    assert result.reason_code == "actor_unauthorized"

    # Admin accepted
    result = try_transition(
        table, Phase.SPEC_DRAFT, "spec_draft_to_specification_approval",
        _ctx(actor_role="administrator", guard_results=guard_results),
    )
    assert result.ok is True
    assert result.new_phase == Phase.SPECIFICATION_APPROVAL


# -------- test 5: terminal phase has no outgoing active transition --------
def test_5_terminal_phase_has_no_outgoing_active_transition(transitions_path: Path) -> None:
    from usf.domain.phases import Phase

    table = _table(transitions_path)
    for t in table.active_transitions:
        assert t.from_phase != Phase.SPECIFICATION_APPROVAL, \
            f"active transition {t.id} leaves terminal phase"
    assert table.terminal_phase == Phase.SPECIFICATION_APPROVAL
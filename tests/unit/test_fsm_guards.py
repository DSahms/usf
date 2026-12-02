"""Slice 4 unit tests — guard precondition checks."""

from __future__ import annotations

from usf.domain.fsm import TransitionContext
from usf.domain.guards import check


def test_empty_requires_passes() -> None:
    assert check([], TransitionContext()) == (True, None)


def test_admin_role_passes_for_administrator() -> None:
    ctx = TransitionContext(actor_role="administrator")
    assert check(["actor_role_administrator"], ctx) == (True, None)


def test_admin_role_fails_for_operator() -> None:
    ctx = TransitionContext(actor_role="operator")
    assert check(["actor_role_administrator"], ctx) == (False, "actor_unauthorized")


def test_named_guard_passes_when_true() -> None:
    ctx = TransitionContext(guard_results={"spec_draft_artifact_exists": True})
    assert check(["spec_draft_artifact_exists"], ctx) == (True, None)


def test_named_guard_fails_when_missing() -> None:
    ok, reason = check(["spec_draft_artifact_exists"], TransitionContext())
    assert ok is False
    assert reason == "guard_failed:spec_draft_artifact_exists"


def test_named_guard_fails_when_false() -> None:
    ctx = TransitionContext(guard_results={"contract_validated": False})
    assert check(["contract_validated"], ctx) == (False, "guard_failed:contract_validated")


def test_first_failure_wins_in_order() -> None:
    ctx = TransitionContext(actor_role="operator")
    ok, reason = check(["missing_first", "actor_role_administrator"], ctx)
    assert (ok, reason) == (False, "guard_failed:missing_first")

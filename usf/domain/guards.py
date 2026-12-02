"""Transition precondition checks (Slice 4).

Pure functions: no I/O, no clock, no randomness.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from usf.domain.fsm import TransitionContext


def check(requires: list[str], ctx: TransitionContext) -> tuple[bool, str | None]:
    """Evaluate ``requires`` against ``ctx`` in order; first failure wins.

    ``actor_role_administrator`` passes iff the actor role is administrator.
    Any other name passes iff it is present and true in ``ctx.guard_results``.
    Returns ``(True, None)`` when every requirement passes.
    """
    for name in requires:
        if name == "actor_role_administrator":
            if ctx.actor_role != "administrator":
                return False, "actor_unauthorized"
        elif not ctx.guard_results.get(name, False):
            return False, f"guard_failed:{name}"
    return True, None

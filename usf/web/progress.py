"""Wizard progress store (slice 4.2, ADR 0019).

Progress is saved after every step and resumes after a restart, so the
store lives on disk next to the checkout and never in the database.
Only the step number and the operator's non-secret selections persist;
keys are paste-only and are never stored anywhere by this module.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

STATE_FILE = Path(
    os.environ.get("USF_WIZARD_STATE", str(Path(__file__).resolve().parent / "wizard-state.json"))
)
TOTAL_STEPS = 5


def _read_state() -> dict[str, object]:
    try:
        raw = STATE_FILE.read_text(encoding="utf-8")
    except OSError:
        return {}
    try:
        data = json.loads(raw)
    except ValueError:
        return {}
    if isinstance(data, dict):
        return data
    return {}


def _write_state(data: dict[str, object]) -> None:
    STATE_FILE.write_text(json.dumps(data), encoding="utf-8")


def saved_step() -> int:
    """Return the highest saved step number, defaulting to 1."""
    raw = _read_state().get("step", 1)
    try:
        step = int(str(raw))
    except (TypeError, ValueError):
        return 1
    if step < 1:
        return 1
    if step > TOTAL_STEPS:
        return TOTAL_STEPS
    return step


def save_step(step: int) -> int:
    """Persist the current step number and return the saved value."""
    data = _read_state()
    saved = saved_step_value(step)
    data["step"] = saved
    _write_state(data)
    return saved


def saved_step_value(step: int) -> int:
    """Clamp a step number into the valid range without persisting."""
    if step < 1:
        return 1
    if step > TOTAL_STEPS:
        return TOTAL_STEPS
    return step


def save_selection(key: str, value: str) -> None:
    """Persist one non-secret operator selection (provider, model)."""
    data = _read_state()
    selections = data.get("selections")
    if not isinstance(selections, dict):
        selections = {}
    selections[str(key)] = str(value)
    data["selections"] = selections
    _write_state(data)


def saved_selection(key: str, default: str) -> str:
    """Return one persisted selection or the default when missing."""
    data = _read_state()
    selections = data.get("selections")
    if isinstance(selections, dict) and key in selections:
        return str(selections[key])
    return default


def reset_progress() -> None:
    """Clear saved progress back to a fresh first run."""
    try:
        STATE_FILE.unlink()
    except OSError:
        return

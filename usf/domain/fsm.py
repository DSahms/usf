"""Pure domain FSM engine (Slice 4).

Transitions are data: :func:`load_transitions` reads ``transitions.yaml``
with a small stdlib-only reader (pyyaml is not a dependency) and builds a
:class:`TransitionTable`. :func:`try_transition` is total — it never raises
for domain conditions, it returns a :class:`TransitionResult` carrying a
stable ``reason_code``.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from usf.domain.guards import check
from usf.domain.phases import Phase


@dataclass
class Transition:
    """One row of the transition table."""

    id: str
    from_phase: Phase
    to_phase: Phase | str
    trigger: str
    requires: list[str]
    is_exception: bool


@dataclass
class TransitionTable:
    """Active plus exception transitions with the terminal phase."""

    active_transitions: list[Transition]
    exception_transitions: list[Transition]
    terminal_phase: Phase

    def find(self, from_phase: Phase, transition_id: str) -> Transition | None:
        """Return the transition with ``transition_id`` valid from ``from_phase``.

        Exception entries with ``from: "*"`` (``Phase.ANY``) match any phase.
        """
        for candidate in (*self.active_transitions, *self.exception_transitions):
            if candidate.id != transition_id:
                continue
            if candidate.from_phase == Phase.ANY or candidate.from_phase == from_phase:
                return candidate
        return None


@dataclass
class TransitionContext:
    """Inputs the FSM may consult: actor identity plus guard evidence."""

    actor_role: str = "operator"
    actor_id: str = "system"
    guard_results: dict[str, bool] = field(default_factory=dict)


@dataclass
class TransitionResult:
    """Outcome of :func:`try_transition`; ``reason_code`` is None iff ``ok``."""

    ok: bool
    new_phase: Phase | None
    reason_code: str | None


def _parse_scalar(raw: str) -> str:
    text = raw.strip()
    if len(text) >= 2 and text[0] == text[-1] and text[0] in ("'", '"'):
        return text[1:-1]
    return text


def _parse_value(raw: str) -> str | list[str]:
    text = raw.strip()
    if text.startswith("[") and text.endswith("]"):
        inner = text[1:-1].strip()
        if not inner:
            return []
        return [_parse_scalar(part) for part in inner.split(",")]
    return _parse_scalar(text)


def _parse_simple_yaml(text: str) -> dict[str, Any]:
    """Read the restricted YAML subset used by transitions.yaml.

    Supports top-level ``key: scalar`` pairs and top-level ``key:`` blocks
    holding scalar lists (``- item``) or lists of flat dicts (``- key: value``
    followed by further ``key: value`` lines, with inline ``[a, b]`` lists as
    values). Full-line ``#`` comments and blank lines are ignored. Anything
    else raises ValueError.
    """
    root: dict[str, Any] = {}
    current_key: str | None = None
    current_item: dict[str, Any] | None = None
    item_indent = 0
    for lineno, raw_line in enumerate(text.splitlines(), start=1):
        if "\t" in raw_line:
            raise ValueError(f"transitions.yaml line {lineno}: tabs are not allowed")
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        indent = len(raw_line) - len(raw_line.lstrip(" "))
        if indent == 0:
            key, sep, value = stripped.partition(":")
            if not sep or not key.strip():
                raise ValueError(f"transitions.yaml line {lineno}: expected 'key:' or 'key: value'")
            current_item = None
            if value.strip():
                root[key.strip()] = _parse_value(value)
                current_key = None
            else:
                root[key.strip()] = []
                current_key = key.strip()
            continue
        if current_key is None:
            raise ValueError(f"transitions.yaml line {lineno}: nested entry outside a block")
        block = root[current_key]
        if stripped.startswith("- "):
            payload = stripped[2:].strip()
            name, sep, rest = payload.partition(":")
            if sep and (rest.startswith(" ") or rest == ""):
                entry: dict[str, Any] = {name.strip(): _parse_value(rest)}
                block.append(entry)
                current_item = entry
                item_indent = indent
            else:
                block.append(_parse_scalar(payload))
                current_item = None
            continue
        if current_item is None or indent <= item_indent:
            raise ValueError(f"transitions.yaml line {lineno}: unexpected line {stripped!r}")
        key, sep, value = stripped.partition(":")
        if not sep:
            raise ValueError(f"transitions.yaml line {lineno}: expected 'key: value'")
        current_item[key.strip()] = _parse_value(value)
    return root


def _build_transition(entry: dict[str, Any], *, is_exception: bool) -> Transition:
    missing = {"id", "from", "to"} - entry.keys()
    if missing:
        raise ValueError(f"transition entry missing keys: {sorted(missing)}")
    from_raw = entry["from"]
    to_raw = entry["to"]
    from_phase = Phase.ANY if from_raw == "*" else Phase(from_raw)
    to_phase: Phase | str = (
        to_raw if isinstance(to_raw, str) and to_raw.startswith("$") else Phase(to_raw)
    )
    requires = entry.get("requires", [])
    if isinstance(requires, str):
        requires = [requires]
    return Transition(
        id=entry["id"],
        from_phase=from_phase,
        to_phase=to_phase,
        trigger=entry.get("trigger", ""),
        requires=list(requires),
        is_exception=is_exception,
    )


def load_transitions(path: Path) -> TransitionTable:
    """Load ``transitions.yaml`` into a :class:`TransitionTable`.

    Raises ValueError on malformed content, duplicate ids, or unknown phases.
    """
    data = _parse_simple_yaml(path.read_text(encoding="utf-8-sig"))
    for key in ("transitions", "exception_transitions", "terminal_phase"):
        if key not in data:
            raise ValueError(f"transitions.yaml missing required top-level key: {key}")
    active_entries = data["transitions"]
    exception_entries = data["exception_transitions"]
    if not isinstance(active_entries, list) or not isinstance(exception_entries, list):
        raise ValueError("transitions.yaml: transition lists must be lists")
    active = [_build_transition(entry, is_exception=False) for entry in active_entries]
    exceptions = [_build_transition(entry, is_exception=True) for entry in exception_entries]
    seen: set[str] = set()
    for transition in (*active, *exceptions):
        if transition.id in seen:
            raise ValueError(f"transitions.yaml: duplicate transition id: {transition.id}")
        seen.add(transition.id)
    return TransitionTable(
        active_transitions=active,
        exception_transitions=exceptions,
        terminal_phase=Phase(data["terminal_phase"]),
    )


def try_transition(
    table: TransitionTable,
    current: Phase,
    transition_id: str,
    ctx: TransitionContext,
) -> TransitionResult:
    """Attempt ``transition_id`` from ``current``; never raises for domain conditions.

    Order: unknown id → terminal lock → wrong-from → guards → success.
    A ``$previous_phase`` target resolves to ``new_phase=None``: the caller
    resolves the resume target from event history.
    """
    transitions = (*table.active_transitions, *table.exception_transitions)
    target = next((t for t in transitions if t.id == transition_id), None)
    if target is None:
        return TransitionResult(ok=False, new_phase=None, reason_code="unknown_transition")
    if current == table.terminal_phase:
        return TransitionResult(ok=False, new_phase=None, reason_code="invalid_transition")
    matched = table.find(current, transition_id)
    if matched is None:
        return TransitionResult(ok=False, new_phase=None, reason_code="invalid_transition")
    passed, reason = check(matched.requires, ctx)
    if not passed:
        return TransitionResult(ok=False, new_phase=None, reason_code=reason)
    if isinstance(matched.to_phase, Phase):
        return TransitionResult(ok=True, new_phase=matched.to_phase, reason_code=None)
    return TransitionResult(ok=True, new_phase=None, reason_code=None)

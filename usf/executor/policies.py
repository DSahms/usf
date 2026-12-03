"""Validation policy registry (Slice 11 exact_match; Slice 13c analyst.v1)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from uuid import UUID

from pydantic import ValidationError

from usf.domain.errors import ConfigNotFound


@dataclass(frozen=True)
class PolicyContext:
    project_id: UUID
    input_artifact_id: UUID


def _exact_match(inp: bytes, out: str, _ctx: PolicyContext) -> bool:
    return out.encode("utf-8") == inp


def _analyst_v1(inp: bytes, out: str, ctx: PolicyContext) -> bool:
    # Lazy import: contracts/ is not a pip package; only on sys.path at test time.
    from contracts.analyst import (
        AnalystInput,
        AnalystOutput,
        validate_analyst_output,
    )

    try:
        brief = inp.decode("utf-8")
    except UnicodeDecodeError:
        return False
    try:
        inp_model = AnalystInput(
            brief_text=brief,
            project_id=ctx.project_id,
            source_artifact_ids=[ctx.input_artifact_id],
        )
        out_model = AnalystOutput.model_validate_json(out)
    except ValidationError:
        return False
    return validate_analyst_output(inp_model, out_model) == []


_POLICIES: dict[str, Callable[[bytes, str, PolicyContext], bool]] = {
    "exact_match": _exact_match,
    "analyst.v1": _analyst_v1,
}


def check(policy: str, input_content: bytes, output_text: str, ctx: PolicyContext) -> bool:
    """Return True when output_text satisfies the named policy."""
    try:
        fn = _POLICIES[policy]
    except KeyError:
        raise ConfigNotFound(
            f"unknown validation policy: {policy}", context={"policy": policy}
        ) from None
    return fn(input_content, output_text, ctx)

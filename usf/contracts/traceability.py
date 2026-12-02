"""Traceable contract mixin (Slice 7b).

:class:`TraceableContract` is an abstract intermediate base: it adds
traceability fields to every typed artifact but is never registered
itself. Concrete subclasses declare their own ``CONTRACT_TYPE`` and
``SCHEMA_VERSION`` and register normally.
"""

from __future__ import annotations

from typing import ClassVar
from uuid import UUID

from pydantic import Field, model_validator

from usf.contracts.base import Contract


class TraceableContract(Contract):
    """Abstract intermediate with source/requirement traceability fields."""

    _ABSTRACT: ClassVar[bool] = True

    source_artifact_ids: list[UUID] = Field(default_factory=list)
    requirement_ids: list[str] = Field(default_factory=list)
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)

    @model_validator(mode="after")
    def _validate_traceability(self) -> TraceableContract:
        if self.confidence < 1.0 and not self.requirement_ids:
            raise ValueError("confidence below 1.0 requires at least one requirement_id")
        return self

"""Traceable contract mixin (Slice 7b).

:class:`TraceableContract` is an abstract intermediate base: it adds
traceability fields to every typed artifact but is never registered
itself. Concrete subclasses declare their own ``CONTRACT_TYPE`` and
``SCHEMA_VERSION`` and register normally.

Amendment Ruling 11: traceability fields are semantically independent.
No cross-field coupling. ``confidence`` is bounded to [0.0, 1.0] only.
"""

from __future__ import annotations

from typing import ClassVar
from uuid import UUID

from pydantic import Field

from usf.contracts.base import Contract


class TraceableContract(Contract):
    """Abstract intermediate with source/requirement traceability fields."""

    _ABSTRACT: ClassVar[bool] = True

    source_artifact_ids: list[UUID] = Field(default_factory=list)
    requirement_ids: list[str] = Field(default_factory=list)
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)

"""Executor interface (promoted to dataclasses at slice 11; Executor frozen at 7.5)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol
from uuid import UUID


@dataclass(frozen=True)
class Invocation:
    invocation_id: UUID
    project_id: UUID
    cell_id: str
    cell_version: int
    input_artifact_id: UUID


@dataclass(frozen=True)
class ExecutionResult:
    invocation_id: UUID
    artifact_id: UUID | None
    error: str | None


class Executor(Protocol):
    def execute(self, invocation: Invocation) -> ExecutionResult:
        """Execute one cell invocation and return the result."""
        ...

from enum import Enum
from typing import ClassVar
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from usf.contracts.base import Contract
from usf.contracts.traceability import TraceableContract


class Priority(str, Enum):
    MUST = "must"
    SHOULD = "should"
    COULD = "could"


class Requirement(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str = Field(pattern=r"^REQ-\d{3,}$")
    text: str = Field(min_length=10)
    priority: Priority
    acceptance_criteria: list[str] = Field(min_length=1)
    source_refs: list[UUID] = Field(min_length=1)
    confidence: float = Field(ge=0.0, le=1.0)

    @field_validator("text")
    @classmethod
    def _text_not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("text must not be blank")
        return v

    @field_validator("acceptance_criteria")
    @classmethod
    def _criteria_not_blank(cls, v: list[str]) -> list[str]:
        if any(not c.strip() for c in v):
            raise ValueError("acceptance criteria must not be blank")
        return v


class AnalystInput(Contract):
    SCHEMA_VERSION: ClassVar[str] = "1.0.0"
    CONTRACT_TYPE: ClassVar[str] = "analyst.input"

    brief_text: str = Field(min_length=1)
    project_id: UUID
    source_artifact_ids: list[UUID] = Field(min_length=1)

    @field_validator("brief_text")
    @classmethod
    def _brief_not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("brief_text must not be blank")
        return v


class AnalystOutput(TraceableContract):
    SCHEMA_VERSION: ClassVar[str] = "1.0.0"
    CONTRACT_TYPE: ClassVar[str] = "analyst.specification_draft"

    project_id: UUID
    requirements: list[Requirement] = Field(min_length=1)
    assumptions: list[str] = Field(default_factory=list)
    open_questions: list[str] = Field(default_factory=list)
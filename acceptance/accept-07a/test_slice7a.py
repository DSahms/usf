"""Slice 7a acceptance tests — Contract base, schema versioning, registry."""
from __future__ import annotations
import pytest
from pydantic import ValidationError

from .conftest import _unique_suffix_factory as _u  # noqa: F401


def test_1_contract_requires_schema_version(_unique_suffix_factory) -> None:
    """A subclass without SCHEMA_VERSION is rejected at class definition."""
    from usf.contracts.base import Contract, ContractDefinitionError

    utype = _unique_suffix_factory("test_1")

    with pytest.raises(ContractDefinitionError):
        class NoVersion(Contract):  # type: ignore[call-arg]
            CONTRACT_TYPE = utype
            # SCHEMA_VERSION intentionally omitted
            x: int


def test_2_contract_requires_contract_type(_unique_suffix_factory) -> None:
    """A subclass without CONTRACT_TYPE is rejected at class definition."""
    from usf.contracts.base import Contract, ContractDefinitionError

    with pytest.raises(ContractDefinitionError):
        class NoType(Contract):  # type: ignore[call-arg]
            SCHEMA_VERSION = "v1"
            # CONTRACT_TYPE intentionally omitted
            x: int


def test_3_version_bump_without_helper_rejected(_unique_suffix_factory) -> None:
    """Registering v2 of an existing CONTRACT_TYPE without from_previous is rejected."""
    from usf.contracts.base import Contract, ContractDefinitionError

    utype = _unique_suffix_factory("test_3")

    class V1(Contract):
        CONTRACT_TYPE = utype
        SCHEMA_VERSION = "v1"
        x: int

    with pytest.raises(ContractDefinitionError):
        class V2(Contract):  # type: ignore[call-arg]
            CONTRACT_TYPE = utype
            SCHEMA_VERSION = "v2"
            x: int
            # from_previous intentionally NOT overridden


def test_4_version_bump_with_helper_accepted(_unique_suffix_factory) -> None:
    """With from_previous overridden, v2 of an existing CONTRACT_TYPE registers cleanly."""
    from usf.contracts.base import Contract

    utype = _unique_suffix_factory("test_4")

    class V1(Contract):
        CONTRACT_TYPE = utype
        SCHEMA_VERSION = "v1"
        x: int

    class V2(Contract):
        CONTRACT_TYPE = utype
        SCHEMA_VERSION = "v2"
        x: int
        y: int

        @classmethod
        def from_previous(cls, prev: dict) -> "V2":
            return cls(x=prev["x"], y=0)

    migrated = V2.from_previous({"x": 42})
    assert migrated.x == 42
    assert migrated.y == 0
    assert migrated.SCHEMA_VERSION == "v2"


def test_5_duplicate_version_rejected(_unique_suffix_factory) -> None:
    """Registering the same CONTRACT_TYPE + SCHEMA_VERSION twice is rejected."""
    from usf.contracts.base import Contract, ContractDefinitionError

    utype = _unique_suffix_factory("test_5")

    class First(Contract):
        CONTRACT_TYPE = utype
        SCHEMA_VERSION = "v1"
        x: int

    with pytest.raises(ContractDefinitionError):
        class Second(Contract):  # type: ignore[call-arg]
            CONTRACT_TYPE = utype
            SCHEMA_VERSION = "v1"
            x: int


def test_6_validator_runs_deterministically(_unique_suffix_factory) -> None:
    """Validators run consistently: same input twice gives same output."""
    from pydantic import field_validator
    from usf.contracts.base import Contract

    utype = _unique_suffix_factory("test_6")

    class Doubler(Contract):
        CONTRACT_TYPE = utype
        SCHEMA_VERSION = "v1"
        x: int

        @field_validator("x")
        @classmethod
        def _double(cls, v: int) -> int:
            return v * 2

    a = Doubler(x=5)
    b = Doubler(x=5)
    assert a.x == 10
    assert b.x == 10
    assert a.model_dump() == b.model_dump()


def test_7_rejects_unknown_fields(_unique_suffix_factory) -> None:
    """Contract base has extra='forbid' — unknown fields raise ValidationError."""
    from usf.contracts.base import Contract

    utype = _unique_suffix_factory("test_7")

    class Strict(Contract):
        CONTRACT_TYPE = utype
        SCHEMA_VERSION = "v1"
        x: int

    Strict(x=1)  # valid
    with pytest.raises(ValidationError):
        Strict(x=1, y=2)  # type: ignore[call-arg]
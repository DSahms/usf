"""Slice 7a unit tests — Contract base invariants.

Each test uses a unique CONTRACT_TYPE so the per-process registry never
collides across tests.
"""

from __future__ import annotations

import uuid
from typing import Any

import pytest
from pydantic import ValidationError

from usf.contracts import base as base_module
from usf.contracts.base import Contract, ContractDefinitionError
from usf.domain.errors import ContractDefinitionError as DomainContractDefinitionError


def _utype(base: str) -> str:
    return f"{base}_{uuid.uuid4().hex[:8]}"


def test_error_code_is_stable() -> None:
    assert ContractDefinitionError.code == "contract_definition_invalid"
    assert DomainContractDefinitionError is ContractDefinitionError


def test_missing_schema_version_rejected() -> None:
    with pytest.raises(ContractDefinitionError):

        class NoVersion(Contract):
            CONTRACT_TYPE = _utype("unit_no_version")
            x: int


def test_missing_contract_type_rejected() -> None:
    with pytest.raises(ContractDefinitionError):

        class NoType(Contract):
            SCHEMA_VERSION = "v1"
            x: int


def test_first_version_registers_in_registry() -> None:
    utype = _utype("unit_registers")

    class V1(Contract):
        CONTRACT_TYPE = utype
        SCHEMA_VERSION = "v1"
        x: int

    assert base_module._REGISTRY[utype]["v1"] is V1


def test_duplicate_type_and_version_rejected() -> None:
    utype = _utype("unit_duplicate")

    class First(Contract):
        CONTRACT_TYPE = utype
        SCHEMA_VERSION = "v1"
        x: int

    with pytest.raises(ContractDefinitionError):

        class Second(Contract):
            CONTRACT_TYPE = utype
            SCHEMA_VERSION = "v1"
            x: int


def test_version_bump_without_helper_rejected() -> None:
    utype = _utype("unit_bump_no_helper")

    class V1(Contract):
        CONTRACT_TYPE = utype
        SCHEMA_VERSION = "v1"
        x: int

    assert V1(x=1).x == 1
    with pytest.raises(ContractDefinitionError):

        class V2(Contract):
            CONTRACT_TYPE = utype
            SCHEMA_VERSION = "v2"
            x: int


def test_version_bump_with_helper_accepted_and_migrates() -> None:
    utype = _utype("unit_bump_helper")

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
        def from_previous(cls, prev: dict[str, Any]) -> V2:
            return cls(x=prev["x"], y=0)

    migrated = V2.from_previous({"x": 42})
    assert migrated.x == 42
    assert migrated.y == 0
    assert base_module._REGISTRY[utype]["v2"] is V2


def test_inherited_helper_does_not_count_for_new_version() -> None:
    utype = _utype("unit_inherited")

    class V1(Contract):
        CONTRACT_TYPE = utype
        SCHEMA_VERSION = "v1"
        x: int

    class V2(Contract):
        CONTRACT_TYPE = utype
        SCHEMA_VERSION = "v2"
        x: int

        @classmethod
        def from_previous(cls, prev: dict[str, Any]) -> V2:
            return cls(x=prev["x"])

    with pytest.raises(ContractDefinitionError):

        class V3(V2):
            CONTRACT_TYPE = utype
            SCHEMA_VERSION = "v3"
            x: int

    assert base_module._REGISTRY[utype]["v2"] is V2
    assert "v3" not in base_module._REGISTRY[utype]


def test_base_contract_itself_is_not_registered() -> None:
    registered: set[type[Contract]] = set()
    for versions in base_module._REGISTRY.values():
        registered.update(versions.values())
    assert Contract not in registered


def test_extra_fields_forbidden() -> None:
    utype = _utype("unit_strict")

    class Strict(Contract):
        CONTRACT_TYPE = utype
        SCHEMA_VERSION = "v1"
        x: int

    assert Strict(x=1).x == 1
    with pytest.raises(ValidationError):
        Strict(x=1, y=2)  # type: ignore[call-arg]


def test_base_from_previous_raises_not_implemented() -> None:
    utype = _utype("unit_base_helper")

    class Only(Contract):
        CONTRACT_TYPE = utype
        SCHEMA_VERSION = "v1"
        x: int

    with pytest.raises(NotImplementedError):
        Only.from_previous({"x": 1})

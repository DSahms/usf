"""Slice 7b property tests — TraceableContract invariants.

Amendment Ruling 11: traceability fields are semantically independent.
No cross-field coupling. Any combination of confidence, requirement_ids,
and source_artifact_ids is valid as long as confidence is in [0.0, 1.0].

Every generated ``CONTRACT_TYPE`` is unique so the per-process registry
never collides across examples.
"""

from __future__ import annotations

import uuid
from typing import Any
from uuid import UUID

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from pydantic import ValidationError

from usf.contracts import base as base_module
from usf.contracts.base import Contract
from usf.contracts.traceability import TraceableContract

_PayloadContract = Any

_valid_confidence = st.floats(min_value=0.0, max_value=1.0, allow_nan=False, allow_infinity=False)
_req_ids = st.lists(st.text(min_size=1, max_size=20), min_size=0, max_size=5)
_uuids = st.lists(st.uuids(), min_size=0, max_size=5)


def _define(utype: str, version: str = "v1") -> _PayloadContract:
    class _P(TraceableContract):
        CONTRACT_TYPE = utype
        SCHEMA_VERSION = version
        payload: str

    return _P


@given(confidence=_valid_confidence, req_ids=_req_ids, artifact_ids=_uuids)
@settings(max_examples=50, deadline=None)
def test_prop_roundtrip_serialization(
    confidence: float, req_ids: list[str], artifact_ids: list[UUID]
) -> None:
    """Any valid instance round-trips through model_dump / model_validate."""
    cls = _define(f"prop_rt_{uuid.uuid4().hex[:8]}")
    original = cls(
        payload="hello",
        confidence=confidence,
        requirement_ids=req_ids,
        source_artifact_ids=artifact_ids,
    )
    dumped = original.model_dump()
    assert dumped["source_artifact_ids"] == artifact_ids
    assert dumped["requirement_ids"] == req_ids
    assert dumped["confidence"] == confidence
    assert cls.model_validate(dumped).model_dump() == dumped


@given(confidence=_valid_confidence)
@settings(max_examples=25, deadline=None)
def test_prop_confidence_range_invariant(confidence: float) -> None:
    """Any confidence in [0, 1] is accepted; anything outside is rejected."""
    cls = _define(f"prop_conf_{uuid.uuid4().hex[:8]}")
    cls(payload="x", confidence=confidence)
    for bad in (-0.001, 1.001, -1.0, 2.0):
        with pytest.raises(ValidationError):
            cls(payload="x", confidence=bad)


@given(req_ids=_req_ids, artifact_ids=_uuids)
@settings(max_examples=50, deadline=None)
def test_prop_fields_independent(req_ids: list[str], artifact_ids: list[UUID]) -> None:
    """Fields are independent: any confidence pairs with any req/artifact ids."""
    cls = _define(f"prop_rule_{uuid.uuid4().hex[:8]}")
    cls(payload="x", confidence=1.0, requirement_ids=req_ids)
    cls(payload="x", confidence=0.5, requirement_ids=req_ids)
    cls(
        payload="x",
        confidence=0.5,
        requirement_ids=req_ids,
        source_artifact_ids=artifact_ids,
    )
    cls(payload="x", confidence=0.0)


@given(artifact_ids=_uuids)
@settings(max_examples=25, deadline=None)
def test_prop_defaults_and_uuid_types(artifact_ids: list[UUID]) -> None:
    """Defaults are empty lists / 1.0 confidence; UUIDs are preserved."""
    cls = _define(f"prop_defaults_{uuid.uuid4().hex[:8]}")
    blank = cls(payload="x")
    assert blank.source_artifact_ids == []
    assert blank.requirement_ids == []
    assert blank.confidence == 1.0
    inst = cls(payload="x", source_artifact_ids=artifact_ids)
    assert inst.source_artifact_ids == artifact_ids
    assert all(isinstance(item, UUID) for item in inst.source_artifact_ids)


def test_abstract_intermediate_is_not_registered() -> None:
    """TraceableContract itself never lands in the registry."""
    registered: set[type[Contract]] = set()
    for versions in base_module._REGISTRY.values():
        registered.update(versions.values())
    assert TraceableContract not in registered
    assert Contract not in registered

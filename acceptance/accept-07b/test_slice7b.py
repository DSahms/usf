"""Slice 7b acceptance tests — traceability fields, property tests."""
from __future__ import annotations
from uuid import UUID, uuid4
import pytest
from pydantic import ValidationError
from hypothesis import given, strategies as st, settings

from .conftest import _unique_suffix_factory as _u  # noqa: F401


def _make_traceable(utype: str):
    from usf.contracts.base import Contract
    from usf.contracts.traceability import TraceableContract

    class _T(TraceableContract):
        CONTRACT_TYPE = utype
        SCHEMA_VERSION = "v1"
        payload: str

    return _T


def test_1_traceability_fields_present_on_traceable_subclass(
    _unique_suffix_factory,
) -> None:
    """Every TraceableContract subclass exposes the three traceability fields."""
    T = _make_traceable(_unique_suffix_factory("t1"))
    instance = T(payload="x")
    dump = instance.model_dump()
    assert "source_artifact_ids" in dump
    assert "requirement_ids" in dump
    assert "confidence" in dump
    assert dump["source_artifact_ids"] == []
    assert dump["requirement_ids"] == []
    assert dump["confidence"] == 1.0


def test_2_confidence_range_enforced(_unique_suffix_factory) -> None:
    """confidence must be in [0.0, 1.0]."""
    T = _make_traceable(_unique_suffix_factory("t2"))
    T(payload="x", confidence=0.0)
    T(payload="x", confidence=0.5)
    T(payload="x", confidence=1.0)
    with pytest.raises(ValidationError):
        T(payload="x", confidence=-0.01)
    with pytest.raises(ValidationError):
        T(payload="x", confidence=1.01)


def test_3_non_empty_requirement_ids_when_confidence_below_one(
    _unique_suffix_factory,
) -> None:
    """confidence < 1.0 requires at least one requirement_id."""
    T = _make_traceable(_unique_suffix_factory("t3"))
    # confidence = 1.0 allows empty requirement_ids
    T(payload="x", confidence=1.0)
    # confidence < 1.0 requires at least one
    with pytest.raises(ValidationError):
        T(payload="x", confidence=0.9)
    T(payload="x", confidence=0.9, requirement_ids=["REQ-1"])


def test_4_source_artifact_ids_are_uuids(_unique_suffix_factory) -> None:
    """source_artifact_ids must be UUID instances."""
    T = _make_traceable(_unique_suffix_factory("t4"))
    u1 = uuid4()
    u2 = uuid4()
    inst = T(payload="x", source_artifact_ids=[u1, u2])
    assert inst.source_artifact_ids == [u1, u2]
    with pytest.raises(ValidationError):
        T(payload="x", source_artifact_ids=["not-a-uuid"])


# -------- Hypothesis property tests --------

@given(
    confidence=st.floats(min_value=0.0, max_value=1.0, allow_nan=False, allow_infinity=False),
    req_ids=st.lists(st.text(min_size=1, max_size=20), min_size=0, max_size=5),
)
@settings(max_examples=50, deadline=None)
def test_5_prop_roundtrip_serialization(confidence: float, req_ids: list[str]) -> None:
    """Any valid TraceableContract round-trips through model_dump / model_validate."""
    from usf.contracts.base import Contract  # noqa: F401
    from usf.contracts.traceability import TraceableContract
    import uuid

    utype = f"prop_rt_{uuid.uuid4().hex[:8]}"

    class _P(TraceableContract):
        CONTRACT_TYPE = utype
        SCHEMA_VERSION = "v1"
        payload: str

    # Only construct valid instances: if confidence < 1.0, req_ids must be non-empty.
    if confidence < 1.0 and not req_ids:
        req_ids = ["REQ-1"]

    original = _P(payload="hello", confidence=confidence, requirement_ids=req_ids)
    dumped = original.model_dump()
    reconstructed = _P.model_validate(dumped)
    assert reconstructed.model_dump() == dumped


@given(confidence=st.floats(min_value=0.0, max_value=1.0, allow_nan=False, allow_infinity=False))
@settings(max_examples=50, deadline=None)
def test_6_prop_confidence_range_invariant(confidence: float) -> None:
    """Any confidence in [0, 1] is accepted; anything outside is rejected."""
    from usf.contracts.traceability import TraceableContract
    import uuid

    utype = f"prop_conf_{uuid.uuid4().hex[:8]}"

    class _P(TraceableContract):
        CONTRACT_TYPE = utype
        SCHEMA_VERSION = "v1"
        payload: str

    # In range: accepted
    _P(payload="x", confidence=confidence)
    # Out of range: rejected (test boundaries precisely)
    for bad in (-0.001, 1.001, -1.0, 2.0):
        with pytest.raises(ValidationError):
            _P(payload="x", confidence=bad)
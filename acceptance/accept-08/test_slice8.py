import json
import subprocess
import sys
from pathlib import Path
from uuid import UUID

import pytest
from pydantic import ValidationError

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from contracts.analyst import (  # noqa: E402
    AnalystInput,
    AnalystOutput,
    validate_analyst_output,
)

FIX = ROOT / "contracts" / "analyst" / "fixtures"
PAIRS = ["golden_1", "golden_2"]
BASE_TAG = "v0.8.1"


def _raw(name: str, kind: str) -> dict:
    return json.loads((FIX / f"{name}_{kind}.json").read_text(encoding="utf-8"))


def _load(name: str):
    inp = AnalystInput.model_validate(_raw(name, "input"))
    out = AnalystOutput.model_validate(_raw(name, "output"))
    return inp, out


@pytest.mark.parametrize("name", PAIRS)
def test_golden_pair_is_valid_and_admissible(name):
    inp, out = _load(name)
    assert validate_analyst_output(inp, out) == []


def test_golden_2_low_confidence_needs_no_extra_rule():
    # Ruling 11: confidence < 1.0 is independent of refs.
    _, out = _load("golden_2")
    assert any(r.confidence < 1.0 for r in out.requirements)


def test_contract_identity():
    assert AnalystInput.CONTRACT_TYPE == "analyst.input"
    assert AnalystOutput.CONTRACT_TYPE == "analyst.specification_draft"
    assert AnalystInput.SCHEMA_VERSION and AnalystOutput.SCHEMA_VERSION


def _mut_req(raw: dict, **changes) -> dict:
    raw["requirements"][0].update(changes)
    return raw


@pytest.mark.parametrize(
    "mutate",
    [
        lambda r: _mut_req(r, id="REQ-1"),
        lambda r: _mut_req(r, id="req-001"),
        lambda r: _mut_req(r, acceptance_criteria=[]),
        lambda r: _mut_req(r, acceptance_criteria=["  "]),
        lambda r: _mut_req(r, confidence=1.5),
        lambda r: _mut_req(r, confidence=-0.1),
        lambda r: _mut_req(r, source_refs=[]),
        lambda r: _mut_req(r, priority="urgent"),
        lambda r: r.update(requirements=[]) or r,
    ],
)
def test_model_rejects_malformed_output(mutate):
    raw = _raw("golden_1", "output")
    with pytest.raises(ValidationError):
        AnalystOutput.model_validate(mutate(raw))


@pytest.mark.parametrize(
    "mutate",
    [
        lambda r: r.update(brief_text="   ") or r,
        lambda r: r.update(source_artifact_ids=[]) or r,
        lambda r: r.pop("project_id") and r,
    ],
)
def test_model_rejects_malformed_input(mutate):
    raw = _raw("golden_1", "input")
    with pytest.raises(ValidationError):
        AnalystInput.model_validate(mutate(raw))


def test_suite_flags_project_mismatch():
    inp, out = _load("golden_1")
    bad = out.model_copy(update={"project_id": UUID(int=5)})
    assert "A001" in {v.code for v in validate_analyst_output(inp, bad)}


def test_suite_flags_duplicate_id():
    inp, out = _load("golden_1")
    r0, r1 = out.requirements
    bad = out.model_copy(update={"requirements": [r0, r1.model_copy(update={"id": r0.id})]})
    assert "A002" in {v.code for v in validate_analyst_output(inp, bad)}


def test_suite_flags_unknown_source_ref():
    inp, out = _load("golden_1")
    r0, r1 = out.requirements
    r0 = r0.model_copy(update={"source_refs": [UUID(int=999)]})
    bad = out.model_copy(update={"requirements": [r0, r1]})
    assert "A003" in {v.code for v in validate_analyst_output(inp, bad)}


def test_suite_flags_duplicate_text():
    inp, out = _load("golden_1")
    r0, r1 = out.requirements
    r1 = r1.model_copy(update={"text": r0.text.upper()})
    bad = out.model_copy(update={"requirements": [r0, r1]})
    assert "A004" in {v.code for v in validate_analyst_output(inp, bad)}


def test_builder_diff_touches_nothing_under_contracts_analyst():
    diff = subprocess.run(
        ["git", "diff", "--name-only", BASE_TAG, "--", "contracts/analyst"],
        cwd=ROOT, capture_output=True, text=True, check=True,
    ).stdout.strip()
    status = subprocess.run(
        ["git", "status", "--porcelain", "contracts/analyst"],
        cwd=ROOT, capture_output=True, text=True, check=True,
    ).stdout.strip()
    assert diff == "" and status == ""
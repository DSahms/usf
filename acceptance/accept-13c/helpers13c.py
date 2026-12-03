"""Helpers for slice 13c frozen tests (Ruling 28)."""
from __future__ import annotations

import json
import uuid
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

from usf.gateway.protocol import GatewayResponse

REPO_ROOT = Path(__file__).resolve().parents[2]


def new_name(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:10]}"


def load_seed() -> dict:
    return json.loads((REPO_ROOT / "seed" / "analyst.json").read_text(encoding="utf-8"))


def brief_bytes() -> bytes:
    return (
        b"Build a CLI tool that converts CSV files to JSON. "
        b"It must accept an input path and an output path."
    )


def valid_output(project_id, source_artifact_id) -> dict:
    return {
        "project_id": str(project_id),
        "requirements": [
            {
                "id": "REQ-001",
                "text": "The tool converts a CSV file to JSON given input and output paths.",
                "priority": "must",
                "acceptance_criteria": [
                    "Given a valid CSV and both paths, a JSON file is written.",
                ],
                "source_refs": [str(source_artifact_id)],
                "confidence": 1.0,
            }
        ],
        "assumptions": [],
        "open_questions": [],
    }


def make_invocation(ns: SimpleNamespace, world: SimpleNamespace, **over):
    base = dict(
        invocation_id=uuid.uuid4(),
        project_id=world.project.id,
        cell_id="analyst-cell",
        cell_version=1,
        input_artifact_id=world.input.artifact_id,
    )
    base.update(over)
    return ns.Invocation(**base)


def price_table(ns: SimpleNamespace, model: str = "fake-1",
                p: Decimal = Decimal("1"), c: Decimal = Decimal("1")):
    return ns.cost.PriceTable(prices={
        model: ns.cost.ModelPrice(prompt_usd_per_1k=p, completion_usd_per_1k=c)
    })


class ScriptedGateway:
    """Replays a fixed sequence of GatewayResponse objects."""
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = 0

    def complete(self, request):
        if self.calls >= len(self.responses):
            raise RuntimeError(f"ScriptedGateway exhausted at call {self.calls}")
        r = self.responses[self.calls]
        self.calls += 1
        return r


def json_response(payload: dict, model: str = "fake-1",
                  prompt_tokens: int = 10, completion_tokens: int = 50,
                  cost: Decimal = Decimal("0.01")) -> GatewayResponse:
    return GatewayResponse(
        text=json.dumps(payload),
        model=model,
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        cost_usd=cost,
    )
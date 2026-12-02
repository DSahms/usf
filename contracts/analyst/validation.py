from dataclasses import dataclass

from contracts.analyst.models import AnalystInput, AnalystOutput


@dataclass(frozen=True)
class Violation:
    code: str
    detail: str


def validate_analyst_output(inp: AnalystInput, out: AnalystOutput) -> list[Violation]:
    """Deterministic cross-object checks. Empty list means admissible.

    A001 project_id mismatch
    A002 duplicate requirement id
    A003 requirement cites a source artifact not in the input
    A004 duplicate requirement text (case-insensitive)
    """
    violations: list[Violation] = []

    if out.project_id != inp.project_id:
        violations.append(Violation("A001", "output project_id differs from input"))

    seen_ids: set[str] = set()
    seen_text: set[str] = set()
    allowed = set(inp.source_artifact_ids)
    for req in out.requirements:
        if req.id in seen_ids:
            violations.append(Violation("A002", f"duplicate id {req.id}"))
        seen_ids.add(req.id)

        key = " ".join(req.text.lower().split())
        if key in seen_text:
            violations.append(Violation("A004", f"duplicate text in {req.id}"))
        seen_text.add(key)

        for ref in req.source_refs:
            if ref not in allowed:
                violations.append(Violation("A003", f"{req.id} cites unknown source {ref}"))

    return violations
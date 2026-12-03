"""Unit tests for scripts/tripwires.py (stdlib only)."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

TRIP = Path(__file__).resolve().parents[2] / "scripts" / "tripwires.py"


def run(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(TRIP), *args], capture_output=True, text=True, check=False
    )


def test_skip_ban_clean_on_repo() -> None:
    r = run("skip-ban")
    assert r.returncode == 0, r.stdout


def test_report_empty_sections(tmp_path: Path) -> None:
    p = tmp_path / "r.md"
    p.write_text("Open questions\nNone\nAssumptions\nn/a\n", encoding="utf-8")
    assert run("report", "--file", str(p)).returncode == 0


def test_report_nonempty_open_questions(tmp_path: Path) -> None:
    p = tmp_path / "r.md"
    p.write_text("Open questions\nShould we X?\nAssumptions\nNone\n", encoding="utf-8")
    r = run("report", "--file", str(p))
    assert r.returncode != 0
    assert "open questions" in r.stdout


def test_report_nonempty_assumptions(tmp_path: Path) -> None:
    p = tmp_path / "r.md"
    p.write_text("## Assumptions\nWe assume Y.\n", encoding="utf-8")
    # "## Assumptions" is not the bare heading so sections are absent -> empty.
    assert run("report", "--file", str(p)).returncode == 0


def test_report_heading_case_insensitive(tmp_path: Path) -> None:
    p = tmp_path / "r.md"
    p.write_text("OPEN QUESTIONS\n-\nASSUMPTIONS\nEmpty\n", encoding="utf-8")
    assert run("report", "--file", str(p)).returncode == 0


def test_report_ignores_later_sections(tmp_path: Path) -> None:
    p = tmp_path / "r.md"
    p.write_text(
        "open questions\nnone\nassumptions\nnone\nproposed ledger entry\n- 2026-01-01: x\n",
        encoding="utf-8",
    )
    assert run("report", "--file", str(p)).returncode == 0


def _deferral_names_live() -> list[str]:
    repo = Path(__file__).resolve().parents[2]
    names: list[str] = []
    for line in (repo / "docs" / "DEFERRED.md").read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line.startswith("|") and "Deferred item" not in line and "---" not in line:
            cells = [c.strip() for c in line.split("|")]
            if len(cells) > 1 and cells[1]:
                names.append(cells[1].lower())
    return names


def test_deferral_promoted_items_no_longer_trigger() -> None:
    import importlib.util

    spec = importlib.util.spec_from_file_location("tripwires", str(TRIP))
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    names = _deferral_names_live()
    lowered = " ".join(names)
    assert "fastapi" not in lowered
    assert "admin ui" not in lowered
    hits = mod._deferral_hits(names, ["usf/web/admin.py", "usf/web/app.py"])
    assert hits == []
    assert "customer kiosk" in names
    hits = mod._deferral_hits(names, ["usf/temporal/adapter.py"])
    assert len(hits) == 1 and "temporal adapter" in hits[0]

"""Unit tests for scripts/ledger.py. Temp copies only; never the real ledger."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

LEDGER = Path(__file__).resolve().parents[2] / "scripts" / "ledger.py"

SAMPLE = (
    "# Ledger\n\n"
    "| Slice | Name | Status | Tag | Acceptance | Open |\n"
    "|---|---|---|---|---|---|\n"
    "| 0 | S | accepted | v0.1 | 16/16 | none |\n\n"
    "- 2026-12-01: v0.1 = slice 0 accepted\n\n"
    "## Rulings ledger\n"
    "- Ruling 1: first\n"
    "- Ruling 2: second\n"
)


@pytest.fixture
def ledger_copy(tmp_path: Path) -> Path:
    p = tmp_path / "BUILD_STATE.md"
    p.write_text(SAMPLE, encoding="utf-8", newline="")
    return p


def run(sub: str, *args: str, ledger_copy: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(LEDGER), "--file", str(ledger_copy), sub, *args],
        capture_output=True,
        text=True,
        check=False,
    )


def test_next_ruling(ledger_copy: Path) -> None:
    r = run("next-ruling", ledger_copy=ledger_copy)
    assert r.returncode == 0
    assert r.stdout.strip() == "3"


def test_add_ruling(ledger_copy: Path) -> None:
    r = run("add-ruling", "--text", "third ruling", ledger_copy=ledger_copy)
    assert r.returncode == 0
    text = ledger_copy.read_text(encoding="utf-8")
    assert "- Ruling 3: third ruling" in text
    assert SAMPLE.split("\n") == text.replace("- Ruling 3: third ruling\n", "").split("\n")


def test_add_dated_explicit_date(ledger_copy: Path) -> None:
    r = run("add-dated", "--text", "2026-12-03: smoke passed", ledger_copy=ledger_copy)
    assert r.returncode == 0
    assert "- 2026-12-03: smoke passed" in ledger_copy.read_text(encoding="utf-8")


def test_add_ruling_rejects_non_ascii(ledger_copy: Path) -> None:
    before = ledger_copy.read_bytes()
    r = run("add-ruling", "--text", "caf\u00e9", ledger_copy=ledger_copy)
    assert r.returncode != 0
    assert ledger_copy.read_bytes() == before


def test_check_passes_on_sample(ledger_copy: Path) -> None:
    # v0.1 is a real git tag, so the sample slice row verifies clean.
    r = run("check", ledger_copy=ledger_copy)
    assert r.returncode == 0
    assert r.stdout.startswith("OK:")


def test_check_rejects_non_ascii(ledger_copy: Path) -> None:
    with open(ledger_copy, "ab") as fh:
        fh.write("caf\xe9\n".encode("latin-1"))
    r = run("check", ledger_copy=ledger_copy)
    assert r.returncode != 0


def test_check_rejects_unknown_tag(ledger_copy: Path) -> None:
    with open(ledger_copy, "a", encoding="utf-8", newline="") as fh:
        fh.write("| 99 | X | accepted | v9.99-nope | 1/1 | none |\n")
    r = run("check", ledger_copy=ledger_copy)
    assert r.returncode != 0


def test_add_slice_row(ledger_copy: Path) -> None:
    row = "| 1 | T | accepted | v0.1 | 16/16 | none |"
    r = run("add-slice-row", "--row", row, ledger_copy=ledger_copy)
    assert r.returncode == 0
    text = ledger_copy.read_text(encoding="utf-8")
    assert text.endswith(row + "\n")

    bad = run("add-slice-row", "--row", "| 2 | short |", ledger_copy=ledger_copy)
    assert bad.returncode != 0

    non_ascii = run("add-slice-row", "--row", "| caf\u00e9 |", ledger_copy=ledger_copy)
    assert non_ascii.returncode != 0

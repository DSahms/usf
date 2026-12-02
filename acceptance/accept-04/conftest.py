"""Fixtures for slice 4 acceptance tests."""
from __future__ import annotations
from pathlib import Path
import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]

@pytest.fixture(scope="session")
def transitions_path() -> Path:
    p = REPO_ROOT / "transitions.yaml"
    assert p.exists(), f"transitions.yaml missing at {p}"
    return p
"""Fixtures for slice 7a acceptance tests."""
from __future__ import annotations
from pathlib import Path
import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]

@pytest.fixture(autouse=True)
def _unique_suffix_factory():
    """Yield a counter for unique CONTRACT_TYPE names per test invocation."""
    import uuid
    def _make(base: str) -> str:
        return f"{base}_{uuid.uuid4().hex[:8]}"
    yield _make
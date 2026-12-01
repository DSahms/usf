"""Slice 0 acceptance tests — repo skeleton, CI, protected-path guard.

These are the frozen contract. They run against the working tree after the
agent has built the slice. Guard tests use a sandbox copy of the repo.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

from .conftest import REPO_ROOT, commit_change, run_guard

# ---------------------------------------------------------------- required files

REQUIRED_FILES = [
    "pyproject.toml",
    "README.md",
    "CONVENTIONS.md",
    "transitions.yaml",
    "BUILD_STATE.md",
    "docs/DEFERRED.md",
    "docs/adr/README.md",
    "docs/adr/0001-events-audit-ledger.md",
    "docs/adr/0002-analyst-llm-only.md",
    "docs/adr/0003-local-cas-outbox.md",
    "docs/adr/0004-postgres-reference-engine.md",
    "docs/adr/0005-event-partitioning.md",
    "docs/adr/0006-secrets-provider.md",
    "docs/adr/0007-fake-provider-ci.md",
    "docs/adr/0008-foundation-terminal-superseded.md",
    "docs/adr/0009-interface-freeze.md",
    "docs/adr/0010-isolation-policy.md",
    "docs/adr/0011-approval-semantics.md",
    "docs/adr/0012-artifact-store-consistency.md",
    "docs/adr/0013-idempotency.md",
    "docs/adr/0014-cost-accounting.md",
    "docs/adr/0015-concurrency.md",
    "docs/adr/0016-cli-actor-identity.md",
    "docs/adr/0017-live-model-acceptance.md",
    "acceptance/accept-00/test_slice0.py",
    "acceptance/accept-00/conftest.py",
    ".pre-commit-config.yaml",
    ".github/workflows/ci.yml",
    "Makefile",
    ".devcontainer/devcontainer.json",
    "scripts/guard_protected_paths.py",
    "tests/unit/test_guard_protected_paths.py",
]


def test_1_repo_has_required_files() -> None:
    missing = [p for p in REQUIRED_FILES if not (REPO_ROOT / p).exists()]
    assert not missing, f"missing required files: {missing}"


# ---------------------------------------------------------------- pyproject

def _pyproject() -> dict:
    if sys.version_info >= (3, 11):
        import tomllib
    else:  # pragma: no cover
        import tomli as tomllib  # type: ignore[no-redef]
    return tomllib.loads((REPO_ROOT / "pyproject.toml").read_text())


def test_2_pyproject_declares_python_312() -> None:
    data = _pyproject()
    rp = data["project"]["requires-python"]
    assert ">=3.12" in rp, f"requires-python must be >=3.12, got {rp}"


PINNED_DEPS = [
    "sqlalchemy", "alembic", "psycopg", "pydantic", "pydantic-settings",
    "litellm", "click", "uuid6", "opentelemetry-api", "opentelemetry-sdk",
]


def test_3_pyproject_has_pinned_deps() -> None:
    data = _pyproject()
    deps = data["project"]["dependencies"]
    joined = " ".join(deps).lower()
    missing = [d for d in PINNED_DEPS if d not in joined]
    assert not missing, f"missing pinned deps: {missing}"
    # every dep must carry an upper bound (comma in the specifier)
    unbounded = [d for d in deps if "," not in d]
    assert not unbounded, f"deps without upper bound: {unbounded}"


# ---------------------------------------------------------------- CI

def test_4_ci_workflow_runs_ruff_mypy_pytest() -> None:
    text = (REPO_ROOT / ".github/workflows/ci.yml").read_text().lower()
    for step in ("ruff", "mypy", "pytest"):
        assert step in text, f"ci.yml missing {step} step"


# ---------------------------------------------------------------- Makefile

@pytest.mark.parametrize("n", ["0", "15"])
def test_5_makefile_has_accept_targets(n: str) -> None:
    # `make -n accept-N` should print the recipe without executing it.
    result = subprocess.run(
        ["make", "-n", f"accept-{n}"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, (
        f"make -n accept-{n} failed: {result.stderr or result.stdout}"
    )


# ---------------------------------------------------------------- guard

PROTECTED_SAMPLES = [
    "CONVENTIONS.md",
    "transitions.yaml",
    "BUILD_STATE.md",
    "docs/DEFERRED.md",
    "README.md",
    "pyproject.toml",
    "docs/adr/0011-approval-semantics.md",
    "acceptance/accept-00/test_slice0.py",
]


@pytest.mark.parametrize("path", PROTECTED_SAMPLES)
def test_6_guard_blocks_protected_path_edit(sandbox: Path, path: str) -> None:
    commit_change(sandbox, path)
    result = run_guard(sandbox)
    assert result.returncode == 1, (
        f"guard did not block {path}; stdout={result.stdout!r} stderr={result.stderr!r}"
    )
    assert path in result.stdout or path in result.stderr, (
        f"guard did not name {path}; got {result.stdout!r}"
    )


def test_7_guard_blocks_dependency_addition(sandbox: Path) -> None:
    pyproject = sandbox / "pyproject.toml"
    original = pyproject.read_text()
    injected = original.replace(
        '"click>=8.1.0,<9.0",',
        '"click>=8.1.0,<9.0",\n    "httpx>=0.27.0,<0.28",',
    )
    assert injected != original, "failed to inject test dependency; template changed"
    pyproject.write_text(injected)
    subprocess.run(["git", "add", "pyproject.toml"], cwd=sandbox, check=True)
    subprocess.run(["git", "commit", "-qm", "inject dep"], cwd=sandbox, check=True)
    result = run_guard(sandbox)
    assert result.returncode == 1, (
        "guard did not block dependency addition; "
        f"stdout={result.stdout!r} stderr={result.stderr!r}"
    )


def test_8_guard_allows_writable_paths(sandbox: Path) -> None:
    # Makefile is a slice-0 writable path.
    commit_change(sandbox, "Makefile", "all:\n\t@echo ok\n")
    result = run_guard(sandbox)
    assert result.returncode == 0, (
        f"guard blocked a writable path; stdout={result.stdout!r} stderr={result.stderr!r}"
    )

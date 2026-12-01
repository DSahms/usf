"""Fixtures for slice 0 acceptance tests.

Provides a sandbox git repository copied from the real repo at HEAD so that
guard tests can apply diffs and invoke the guard script without polluting the
working tree.
"""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]

IGNORE = shutil.ignore_patterns(
    ".git", "__pycache__", "*.pyc", ".venv", "venv",
    ".pytest_cache", ".mypy_cache", ".ruff_cache",
    "node_modules", "cas", "dist", "build", "*.egg-info",
)


@pytest.fixture
def sandbox(tmp_path: Path) -> Path:
    """Copy the repo to a temp dir, init git, commit baseline as v0.0."""
    dest = tmp_path / "repo"
    shutil.copytree(REPO_ROOT, dest, ignore=IGNORE)
    _git(dest, "init", "-q")
    _git(dest, "config", "user.email", "test@example.invalid")
    _git(dest, "config", "user.name", "test")
    _git(dest, "add", "-A")
    _git(dest, "commit", "-qm", "baseline")
    _git(dest, "tag", "v0.0")
    return dest


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=repo, check=True)


def commit_change(repo: Path, relpath: str, content: str | None = None) -> None:
    """Modify a file (or create if content given) and commit it."""
    target = repo / relpath
    target.parent.mkdir(parents=True, exist_ok=True)
    if content is None:
        content = target.read_text() + "\n# tampered by test\n"
    target.write_text(content)
    _git(repo, "add", relpath)
    _git(repo, "commit", "-qm", f"edit {relpath}")


def run_guard(repo: Path, base: str = "v0.0", head: str = "HEAD") -> subprocess.CompletedProcess:
    return subprocess.run(
        ["python", "scripts/guard_protected_paths.py", "--base", base, "--head", head],
        cwd=repo,
        capture_output=True,
        text=True,
    )

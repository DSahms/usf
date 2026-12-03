"""Unit tests for scripts/guard_protected_paths.py.

Self-contained: each test builds a throwaway git repo, commits a baseline
tagged v0.0, applies one diff, and invokes the guard as a subprocess.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "guard_protected_paths.py"

BASE_PYPROJECT = """\
[project]
name = "usf"
version = "0.0.0"
requires-python = ">=3.12,<3.14"
dependencies = [
    "click>=8.1.0,<9.0",
]

[project.optional-dependencies]
dev = [
    "pytest>=8.2.0,<9.0",
]
"""


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True)


def _write(repo: Path, relpath: str, content: str) -> None:
    target = repo / relpath
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content)


def _commit(repo: Path, relpath: str, message: str) -> None:
    _git(repo, "add", relpath)
    _git(repo, "commit", "-qm", message)


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    root = tmp_path / "repo"
    root.mkdir()
    _git(root, "init", "-q")
    _git(root, "config", "user.email", "test@example.invalid")
    _git(root, "config", "user.name", "test")
    _write(root, "pyproject.toml", BASE_PYPROJECT)
    _write(root, "Makefile", "all:\n\t@echo ok\n")
    _write(root, "README.md", "# usf\n")
    _write(root, "CONVENTIONS.md", "# conventions\n")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "baseline")
    _git(root, "tag", "v0.0")
    return root


def _run_guard(repo: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), "--base", "v0.0", "--head", "HEAD"],
        cwd=repo,
        capture_output=True,
        text=True,
        check=False,
    )


def test_clean_tree_exits_zero(repo: Path) -> None:
    result = _run_guard(repo)
    assert result.returncode == 0, f"stdout={result.stdout!r} stderr={result.stderr!r}"
    assert result.stdout == ""


def test_writable_path_edit_exits_zero(repo: Path) -> None:
    _write(repo, "Makefile", "all:\n\t@echo changed\n")
    _commit(repo, "Makefile", "edit makefile")
    result = _run_guard(repo)
    assert result.returncode == 0, f"stdout={result.stdout!r} stderr={result.stderr!r}"


def test_protected_file_edit_exits_one_and_names_path(repo: Path) -> None:
    _write(repo, "CONVENTIONS.md", "# conventions\n\ntampered\n")
    _commit(repo, "CONVENTIONS.md", "tamper conventions")
    result = _run_guard(repo)
    assert result.returncode == 1
    assert "CONVENTIONS.md" in result.stdout


def test_ui_conventions_edit_exits_one(repo: Path) -> None:
    _write(repo, "docs/UI_CONVENTIONS.md", "# look\n")
    _commit(repo, "docs/UI_CONVENTIONS.md", "tamper look")
    result = _run_guard(repo)
    assert result.returncode == 1
    assert "docs/UI_CONVENTIONS.md" in result.stdout


def test_interface_snapshot_edit_exits_one(repo: Path) -> None:
    _write(repo, "docs/interface-snapshot.json", "{}\n")
    _commit(repo, "docs/interface-snapshot.json", "tamper snapshot")
    result = _run_guard(repo)
    assert result.returncode == 1
    assert "docs/interface-snapshot.json" in result.stdout


def test_new_file_under_protected_dir_exits_one(repo: Path) -> None:
    _write(repo, "acceptance/accept-99/extra.py", "# new\n")
    _commit(repo, "acceptance/accept-99/extra.py", "add frozen file")
    result = _run_guard(repo)
    assert result.returncode == 1
    assert "acceptance/accept-99/extra.py" in result.stdout


def test_added_dependency_exits_one(repo: Path) -> None:
    text = (repo / "pyproject.toml").read_text()
    injected = text.replace(
        '"click>=8.1.0,<9.0",',
        '"click>=8.1.0,<9.0",\n    "httpx>=0.27.0,<0.28",',
    )
    assert injected != text
    _write(repo, "pyproject.toml", injected)
    _commit(repo, "pyproject.toml", "inject dep")
    result = _run_guard(repo)
    assert result.returncode == 1
    assert "pyproject.toml" in result.stdout


def test_added_dev_dependency_exits_one(repo: Path) -> None:
    text = (repo / "pyproject.toml").read_text()
    injected = text.replace(
        '"pytest>=8.2.0,<9.0",',
        '"pytest>=8.2.0,<9.0",\n    "hypothesis>=6.100.0,<7.0",',
    )
    assert injected != text
    _write(repo, "pyproject.toml", injected)
    _commit(repo, "pyproject.toml", "inject dev dep")
    result = _run_guard(repo)
    assert result.returncode == 1
    assert "pyproject.toml" in result.stdout


def test_migration_edit_at_base_exits_one(repo: Path) -> None:
    _write(repo, "alembic/versions/abc123_init.py", "# migration\n")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "add migration")
    _git(repo, "tag", "-f", "v0.0")
    _write(repo, "alembic/versions/abc123_init.py", "# migration edited\n")
    _commit(repo, "alembic/versions/abc123_init.py", "edit migration")
    result = _run_guard(repo)
    assert result.returncode == 1
    assert "alembic/versions/abc123_init.py" in result.stdout

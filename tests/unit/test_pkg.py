"""Unit tests for scripts/pkg.py.

Self-contained: each test builds a throwaway git repo with one manifest and
invokes pkg.py as a subprocess with --root/--dispatch overrides.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "pkg.py"


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True)


def _branch(repo: Path) -> str:
    out = subprocess.run(
        ["git", "branch", "--show-current"], cwd=repo, check=True, capture_output=True, text=True
    )
    return out.stdout.strip()


def _write(repo: Path, relpath: str, content: str) -> None:
    target = repo / relpath
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")
    # PowerShell-created JSON files carry a BOM; tolerate the same here.
    if relpath.endswith(".json"):
        raw = target.read_bytes()
        if not raw.startswith(b"\xef\xbb\xbf"):
            target.write_bytes(b"\xef\xbb\xbf" + raw)


MANIFEST = {
    "id": "demo",
    "branch": "pkg/demo",
    "base_tag": "v0.0",
    "tag": "v9.99-demo",
    "gates": [],
    "writable_paths": ["notes/", "reports/"],
    "caps": {"max_files": 6, "max_added_lines_excluding_tests": 250},
    "report_path": "reports/demo.md",
    "context_pack": ["README.md"],
    "tail_file": "packages/demo.tail.md",
}


def _seed_closeout_files(root: Path) -> None:
    repo_root = Path(__file__).resolve().parents[2]
    for name in ("ledger.py", "tripwires.py", "guard_protected_paths.py"):
        _write(root, "scripts/" + name, (repo_root / "scripts" / name).read_text(encoding="utf-8"))
    _write(root, "pyproject.toml", (repo_root / "pyproject.toml").read_text(encoding="utf-8"))
    _write(root, "usf/__init__.py", "")
    _write(root, "tests/test_smoke.py", "def test_ok() -> None:\n    assert True\n")


@pytest.fixture
def env(tmp_path: Path) -> tuple[Path, Path]:
    root = tmp_path / "repo"
    root.mkdir()
    _git(root, "init", "-q")
    _git(root, "config", "user.email", "test@example.invalid")
    _git(root, "config", "user.name", "test")
    _write(root, "README.md", "# demo\n")
    _write(root, "BUILD_STATE.md", "# Ledger\n")
    _write(root, "packages/demo.json", json.dumps(MANIFEST, indent=2) + "\n")
    _write(root, "packages/demo.tail.md", "# tail\n")
    _seed_closeout_files(root)
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "seed")
    _git(root, "tag", "v0.0")
    _git(root, "branch", "-M", "main")
    return root, tmp_path / "dispatch"


def _pkg(
    root: Path, dispatch: Path, *args: str, extra_env: dict[str, str] | None = None
) -> subprocess.CompletedProcess[str]:
    dispatch.mkdir(parents=True, exist_ok=True)
    import os

    run_env = dict(os.environ)
    run_env.pop("USF_APPROVE_DIALOG", None)
    if extra_env:
        run_env.update(extra_env)
    return subprocess.run(
        [sys.executable, str(SCRIPT), "--root", str(root), "--dispatch", str(dispatch), *args],
        capture_output=True,
        text=True,
        check=False,
        env=run_env,
    )


def test_prepare_refuses_dirty_tree(env: tuple[Path, Path]) -> None:
    root, dispatch = env
    _write(root, "scratch.txt", "uncommitted\n")
    r = _pkg(root, dispatch, "prepare", "demo")
    assert r.returncode != 0
    assert "dirty" in r.stderr


def test_leak_hits_scans_added_lines_only(env: tuple[Path, Path]) -> None:
    import importlib.util

    root, _dispatch = env
    # Pre-existing whole-tree content (approver files) must NOT count:
    # leak_hits scans added diff lines only, so seed the patterns at the
    # base tag, then add one doc quote and one live line on a new commit.
    _write(root, "scripts/pkg.py", "check freellmapi- and fllm- patterns\n")
    _write(root, "docs/PROMPT_RULES.md", "run git grep -l -e freellmapi- -e fllm-\n")
    _write(root, "notes/old.txt", "pre-existing freellmapi-zz at base\n")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "leak fixtures at base")
    _git(root, "tag", "-f", "v0.0")
    _write(root, "docs/PROMPT_RULES.md", "run git grep -l -e freellmapi- -e fllm-\nmore docs\n")
    _write(root, "reports/demo.md", "note about fllm- patterns\n")
    _write(root, "notes/leak.txt", "live key freellmapi-zz\n")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "added lines")
    spec = importlib.util.spec_from_file_location("pkgmod", SCRIPT)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    hits = mod.leak_hits(root, "v0.0")
    assert hits == ["notes/leak.txt"], hits


def test_closeout_leak_screen_blocks_live_key(env: tuple[Path, Path]) -> None:
    root, dispatch = env
    _pkg(root, dispatch, "prepare", "demo")
    _git(root, "checkout", "-q", "pkg/demo")
    _write(root, "notes/n.txt", "live key freellmapi-zz\n")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "work")
    _write(
        root,
        "reports/demo.md",
        "files changed\nx\ntests run\nx\ndeviations\nnone\n"
        "open questions\nnone\nassumptions\nnone\n"
        "proposed ledger entry\n- 2026-01-01: demo\n",
    )
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "report")
    r = _pkg(root, dispatch, "closeout", "demo")
    assert r.returncode != 0
    summary = (dispatch / "SUMMARY_demo.txt").read_text(encoding="utf-8")
    assert "FAIL leak-screen" in summary
    assert "notes/n.txt" in summary


def test_prepare_refuses_existing_branch(env: tuple[Path, Path]) -> None:
    root, dispatch = env
    assert _pkg(root, dispatch, "prepare", "demo").returncode == 0
    _git(root, "checkout", "-q", "main")
    r = _pkg(root, dispatch, "prepare", "demo")
    assert r.returncode != 0
    assert "exists" in r.stderr


def test_prepare_twice_same_prefix(env: tuple[Path, Path]) -> None:
    root, dispatch = env
    first = _pkg(root, dispatch, "prepare", "demo")
    assert first.returncode == 0
    _git(root, "checkout", "-q", "main")
    _git(root, "branch", "-D", "-q", "pkg/demo")
    (dispatch / "PKG_STATE_demo.txt").unlink()
    (dispatch / "DISPATCH_demo.md").unlink()
    second = _pkg(root, dispatch, "prepare", "demo")
    assert second.returncode == 0
    assert first.stdout.strip().splitlines()[-1] == second.stdout.strip().splitlines()[-1]


def test_status_unknown_package(env: tuple[Path, Path]) -> None:
    root, dispatch = env
    r = _pkg(root, dispatch, "status", "nope")
    assert r.returncode != 0


def _with_manifest(root: Path, extra: dict) -> None:
    data = dict(MANIFEST)
    data.update(extra)
    _write(root, "packages/demo.json", json.dumps(data, indent=2) + "\n")
    _git(root, "add", "packages/demo.json")
    _git(root, "commit", "-qm", "manifest")
    _git(root, "tag", "-f", "v0.0")


def test_closeout_held_out_missing_dir_fails(env: tuple[Path, Path]) -> None:
    root, dispatch = env
    _with_manifest(root, {"held_out_dir": str(root / "nope")})
    _pkg(root, dispatch, "prepare", "demo")
    _git(root, "checkout", "-q", "pkg/demo")
    _write(root, "notes/n.txt", "x\n")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "work")
    _write(root, "reports/demo.md", "x\n")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "report")
    r = _pkg(root, dispatch, "closeout", "demo")
    assert r.returncode != 0
    summary = (dispatch / "SUMMARY_demo.txt").read_text(encoding="utf-8")
    assert "FAIL held-out" in summary


def test_closeout_ignores_approver_manifest_and_tail(env: tuple[Path, Path]) -> None:
    root, dispatch = env
    _pkg(root, dispatch, "prepare", "demo")
    _git(root, "checkout", "-q", "pkg/demo")
    _write(root, "notes/n.txt", "x\n")
    _write(root, "packages/demo.json", json.dumps(MANIFEST, indent=2) + "\n")
    _write(root, "packages/demo.tail.md", "# tail\n")
    _write(
        root,
        "reports/demo.md",
        "files changed\nx\ntests run\nx\ndeviations\nnone\n"
        "open questions\nnone\nassumptions\nnone\n"
        "proposed ledger entry\n- 2026-01-01: demo\n",
    )
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "work")
    r = _pkg(root, dispatch, "closeout", "demo")
    summary = (dispatch / "SUMMARY_demo.txt").read_text(encoding="utf-8")
    assert "PASS writable-paths" in summary, summary
    assert "packages/demo.json" not in summary.split("files: ")[-1], summary
    assert r.returncode == 0, summary


def test_approve_checks_out_package_branch(env: tuple[Path, Path], tmp_path: Path) -> None:
    root, dispatch = env
    origin = tmp_path / "origin.git"
    subprocess.run(["git", "init", "--bare", "-q", str(origin)], check=True)
    _git(root, "remote", "add", "origin", str(origin))
    _git(root, "push", "-q", "origin", "main")
    _pkg(root, dispatch, "prepare", "demo")
    _git(root, "checkout", "-q", "pkg/demo")
    _write(root, "notes/n.txt", "x\n")
    _write(
        root,
        "reports/demo.md",
        "files changed\nx\ntests run\nx\ndeviations\nnone\n"
        "open questions\nnone\nassumptions\nnone\n"
        "proposed ledger entry\n- 2026-01-01: demo\n",
    )
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "work")
    r = _pkg(root, dispatch, "closeout", "demo")
    assert r.returncode == 0, (dispatch / "SUMMARY_demo.txt").read_text(encoding="utf-8")
    _git(root, "checkout", "-q", "main")
    r = _pkg(root, dispatch, "approve", "demo")
    assert r.returncode == 0, r.stderr
    assert _branch(root) == "main"


def _approve_setup(root: Path, dispatch: Path, tmp_path: Path) -> None:
    origin = tmp_path / "origin.git"
    subprocess.run(["git", "init", "--bare", "-q", str(origin)], check=True)
    _git(root, "remote", "add", "origin", str(origin))
    _git(root, "push", "-q", "origin", "main")
    _pkg(root, dispatch, "prepare", "demo")
    _git(root, "checkout", "-q", "pkg/demo")
    _write(root, "notes/n.txt", "x\n")
    _write(
        root,
        "reports/demo.md",
        "files changed\nx\ntests run\nx\ndeviations\nnone\n"
        "open questions\nnone\nassumptions\nnone\n"
        "proposed ledger entry\n- 2026-01-01: demo\n",
    )
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "work")
    r = _pkg(root, dispatch, "closeout", "demo")
    assert r.returncode == 0, (dispatch / "SUMMARY_demo.txt").read_text(encoding="utf-8")
    _git(root, "checkout", "-q", "main")


def test_approve_dialog_skipped_by_default(
    env: tuple[Path, Path], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root, dispatch = env
    _approve_setup(root, dispatch, tmp_path)
    monkeypatch.delenv("USF_APPROVE_DIALOG", raising=False)
    r = _pkg(root, dispatch, "approve", "demo")
    assert r.returncode == 0, r.stderr
    assert (dispatch / "APPROVE_RESULT_demo.txt").exists()


def test_approve_dialog_opt_in_does_not_block_headless(
    env: tuple[Path, Path], tmp_path: Path
) -> None:
    # The staged APPROVE launcher sets USF_APPROVE_DIALOG=1; the dialog
    # itself must never fail a headless run (ctypes guarded, try/except).
    root, dispatch = env
    _approve_setup(root, dispatch, tmp_path)
    r = _pkg(root, dispatch, "approve", "demo", extra_env={"USF_APPROVE_DIALOG": "1"})
    assert r.returncode == 0, r.stderr
    assert (dispatch / "APPROVE_RESULT_demo.txt").exists()

"""Package watcher (stdlib only). Approver-side builder-package lifecycle.

Manifest schema (packages/<id>.json), all fields required unless noted:
  id: string, kebab-case; must match the file name.
  branch: string, "pkg/<id>".
  base_tag: string, existing git tag the branch starts from.
  tag: string, release tag created by approve (must not exist yet).
  gates: ordered list of {name, acceptance_dir, expected_count}.
  held_out_dir: optional path (absolute, or relative to repo root) to
    held-out tests stored outside the builder checkout; closeout runs
    them and reports PASS/FAIL; absent dir means FAIL when the field
    is set.
  writable_paths: list of repo-relative path prefixes the diff must stay in.
  caps: {max_files, max_added_lines_excluding_tests}.
  report_path: repo-relative path, e.g. reports/<id>.md.
  context_pack: ordered list of repo files concatenated into the dispatch prefix.
  tail_file: repo-relative path, e.g. packages/<id>.tail.md.

Approver files (never builder changes): the package manifest itself
(packages/<id>.json) and its tail file. Closeout ignores these two
paths in the diff, so the manifest may name a base tag that only comes
into existence when the prep merge lands, with no re-tag loop.

The approve completion dialog (Windows message box) appears only when
the USF_APPROVE_DIALOG environment variable is "1". The staged
APPROVE_<id>.cmd launcher sets it; the self-test and unit tests never
set it, so no dialog pops up from automation.

Optional overrides (flags only, defaults run the real workflow):
  --root PATH        repo root (default: this script's parent parent).
  --dispatch PATH    dispatch dir (default: D:/dev/OpenAnthropicSeek/usf-dispatch).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

DEFAULT_DISPATCH = Path("D:/dev/OpenAnthropicSeek/usf-dispatch")

STATE_PREPARED = "prepared"
STATE_BUILT = "built"
STATE_PASSED = "passed"
STATE_APPROVED = "approved"
STATE_REJECTED = "rejected"


def _root(args: argparse.Namespace) -> Path:
    return Path(args.root).resolve() if args.root else Path(__file__).resolve().parents[1]


def _dispatch(args: argparse.Namespace) -> Path:
    return Path(args.dispatch).resolve() if args.dispatch else DEFAULT_DISPATCH


def _run(cwd: Path, *cmd: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(list(cmd), capture_output=True, text=True, check=False, cwd=cwd)


def _with_slash(path: str, prefix: str) -> bool:
    base = prefix if prefix.endswith("/") else prefix + "/"
    return path.startswith(base)


def _load_manifest(root: Path, pkg_id: str) -> dict[str, Any]:
    path = root / "packages" / (pkg_id + ".json")
    if not path.exists():
        print("unknown package: " + pkg_id, file=sys.stderr)
        sys.exit(2)
    with open(path, encoding="utf-8-sig", newline="") as fh:
        data: dict[str, Any] = json.load(fh)
    if data.get("id") != pkg_id or data.get("branch") != "pkg/" + pkg_id:
        print("manifest id/branch mismatch", file=sys.stderr)
        sys.exit(2)
    return data


def _state_file(dispatch: Path, pkg_id: str) -> Path:
    return dispatch / ("PKG_STATE_" + pkg_id + ".txt")


def _write_state(dispatch: Path, pkg_id: str, state: str, tip: str) -> None:
    with open(_state_file(dispatch, pkg_id), "w", encoding="utf-8", newline="") as fh:
        fh.write(state + " " + tip + "\n")


def _read_state(dispatch: Path, pkg_id: str) -> str:
    try:
        with open(_state_file(dispatch, pkg_id), encoding="utf-8", newline="") as fh:
            return fh.read().strip().split()[0]
    except OSError:
        return ""


def _approver_files(manifest: dict[str, Any]) -> frozenset[str]:
    """Manifest and tail paths; owned by the approver, never builder changes."""
    return frozenset({"packages/" + manifest["id"] + ".json", manifest["tail_file"]})


_LEAK_PATTERNS = ("freellmapi-", "fllm-")
_LEAK_EXCLUDE_PREFIXES = ("docs/", "reports/")


def leak_hits(root: Path, base: str, head: str = "HEAD") -> list[str]:
    """Added-line key-pattern matches in the package diff only (stdlib only).

    Scans ``git diff base..head`` added lines for the banned patterns;
    context and removed lines are ignored. Paths under the docs/ and
    reports/ exclusions never count. A branch is clean when no added line
    in the diff contains the banned patterns.
    """
    r = _run(root, "git", "diff", "-U0", base + ".." + head, "--")
    hits: list[str] = []
    current: str | None = None
    for raw in r.stdout.splitlines():
        if raw.startswith("+++ b/"):
            current = raw[len("+++ b/") :].strip()
            continue
        if current is None or not raw.startswith("+") or raw.startswith("+++"):
            continue
        added = raw[1:]
        if _LEAK_PATTERNS[0] not in added and _LEAK_PATTERNS[1] not in added:
            continue
        if any(
            current == prefix or _with_slash(current, prefix) for prefix in _LEAK_EXCLUDE_PREFIXES
        ):
            continue
        if current not in hits:
            hits.append(current)
    return hits


def _package_state(root: Path, dispatch: Path, manifest: dict[str, Any]) -> str:
    pkg_id = manifest["id"]
    if _read_state(dispatch, pkg_id) == STATE_REJECTED:
        return STATE_REJECTED
    tag = manifest["tag"]
    if _run(root, "git", "show-ref", "--verify", "--quiet", "refs/tags/" + tag).returncode == 0:
        return STATE_APPROVED
    summary = dispatch / ("SUMMARY_" + pkg_id + ".txt")
    if summary.exists() and "OVERALL: PASS" in summary.read_text(encoding="utf-8"):
        return STATE_PASSED
    branch = manifest["branch"]
    if _run(root, "git", "show-ref", "--verify", "--quiet", "refs/heads/" + branch).returncode == 0:
        n = _run(root, "git", "rev-list", "--count", manifest["base_tag"] + ".." + branch)
        if n.returncode == 0 and n.stdout.strip() not in ("", "0"):
            return STATE_BUILT
        return STATE_PREPARED
    return "unknown"


PREFIX_INSTRUCTIONS = """BUILDER INSTRUCTIONS (stable; run gates in this order):
1. pytest <each manifest gate dir> -q --import-mode=importlib (exact counts).
2. ruff check usf scripts tests; ruff format --check usf scripts tests.
3. mypy --strict usf scripts; pytest tests -q; tripwires skip-ban.
4. Commit after each gate on the package branch.
5. Write the report with sections: files changed; tests run; deviations;
   open questions; assumptions; proposed ledger entry.
6. Stop only for an ADR conflict, a protected-path need, or a gate still
   failing after 3 of its own retries.
--- context files follow in manifest order ---
"""


def cmd_prepare(args: argparse.Namespace) -> int:
    root = _root(args)
    dispatch = _dispatch(args)
    manifest = _load_manifest(root, args.id)
    pkg_id = manifest["id"]
    branch = manifest["branch"]
    if _run(root, "git", "status", "--porcelain").stdout.strip():
        print("refusing: tree is dirty", file=sys.stderr)
        return 1
    if _run(root, "git", "show-ref", "--verify", "--quiet", "refs/heads/" + branch).returncode == 0:
        print("refusing: branch exists: " + branch, file=sys.stderr)
        return 1
    r = _run(root, "git", "checkout", "-b", branch, manifest["base_tag"])
    if r.returncode != 0:
        print(r.stderr.strip(), file=sys.stderr)
        return 1
    parts = [PREFIX_INSTRUCTIONS]
    for rel in manifest["context_pack"]:
        with open(root / rel, encoding="utf-8", newline="") as fh:
            content = fh.read().replace("\r\n", "\n")
        parts.append("=== " + rel + " ===\n" + content)
    prefix = "\n".join(parts)
    prefix_hash = hashlib.sha256(prefix.encode("utf-8")).hexdigest()
    with open(root / manifest["tail_file"], encoding="utf-8", newline="") as fh:
        tail = fh.read().replace("\r\n", "\n")
    dispatch_file = dispatch / ("DISPATCH_" + pkg_id + ".md")
    with open(dispatch_file, "w", encoding="utf-8", newline="") as fh:
        fh.write(prefix + "\n--- tail ---\n" + tail)
    tip = _run(root, "git", "rev-parse", "HEAD").stdout.strip()
    _write_state(dispatch, pkg_id, STATE_PREPARED, tip)
    print(prefix_hash)
    return 0


def _latest_tag(root: Path) -> str:
    r = _run(root, "git", "tag", "--list", "--sort=-v:refname")
    tags = [t for t in r.stdout.split() if t]
    return tags[0] if tags else "(none)"


def cmd_status(args: argparse.Namespace) -> int:
    root = _root(args)
    dispatch = _dispatch(args)
    branch = _run(root, "git", "branch", "--show-current").stdout.strip()
    head = _run(root, "git", "rev-parse", "--short", "HEAD").stdout.strip()
    print("branch: " + branch + " HEAD: " + head)
    print("latest tag: " + _latest_tag(root))
    lr = _run(root, sys.executable, "scripts/ledger.py", "check")
    print("ledger check: " + ("OK" if lr.returncode == 0 else "FAIL"))
    for path in sorted((root / "packages").glob("*.json")):
        with open(path, encoding="utf-8-sig", newline="") as fh:
            manifest = json.load(fh)
        print("package " + manifest["id"] + ": " + _package_state(root, dispatch, manifest))
    if shutil.which("gh"):
        r = _run(root, "gh", "run", "list", "--limit", "1")
        out = (r.stdout.strip().splitlines() or ["(no runs)"])[0]
        print("last CI run: " + out)
    else:
        print("last CI run: gh not available")
    return 0


def _pytest_count(python: str, root: Path, directory: str) -> tuple[int, int, int]:
    args = (python, "-m", "pytest", "acceptance/" + directory, "-q", "--import-mode=importlib")
    r = _run(root, *args)
    text = r.stdout
    passed = failed = errored = 0
    m = re.search(r"(\d+) passed", text)
    if m:
        passed = int(m.group(1))
    m = re.search(r"(\d+) failed", text)
    if m:
        failed = int(m.group(1))
    m = re.search(r"(\d+) error", text)
    if m:
        errored = int(m.group(1))
    if r.returncode != 0 and (passed, failed) == (0, 0):
        failed = 1
    return passed, failed, errored


def cmd_closeout(args: argparse.Namespace) -> int:
    root = _root(args)
    dispatch = _dispatch(args)
    manifest = _load_manifest(root, args.id)
    pkg_id = manifest["id"]
    base = manifest["base_tag"]
    python = sys.executable
    results: list[tuple[str, bool, str]] = []

    def check(name: str, ok: bool, detail: str = "") -> None:
        results.append((name, ok, detail))

    leak = leak_hits(root, base)
    check("leak-screen", not leak, ",".join(leak) or "clean")

    for gate in manifest["gates"]:
        pgate, fgate, egate = _pytest_count(python, root, gate["acceptance_dir"])
        ok = pgate == gate["expected_count"] and fgate == 0 and egate == 0
        detail = "actual=" + str(pgate) + " expected=" + str(gate["expected_count"])
        check("gate " + gate["name"], ok, detail)

    held_out = manifest.get("held_out_dir", "")
    if held_out:
        hpath = Path(held_out)
        if not hpath.is_absolute():
            hpath = root / hpath
        if hpath.is_dir() and any(hpath.glob("test*.py")):
            r = _run(root, python, "-m", "pytest", str(hpath), "-q")
            hm = re.search(r"(\d+) passed", r.stdout)
            check("held-out", r.returncode == 0, (hm.group(0) if hm else "no count"))
        else:
            check("held-out", False, "missing dir or tests: " + held_out)
    else:
        check("held-out", True, "not configured")

    r = _run(root, python, "-m", "ruff", "check", "usf", "scripts", "tests")
    out = r.stdout.strip()
    check("ruff check", r.returncode == 0, out.splitlines()[-1] if out else "")
    r = _run(root, python, "-m", "ruff", "format", "--check", "usf", "scripts", "tests")
    check("ruff format", r.returncode == 0)
    r = _run(root, python, "-m", "mypy", "--strict", "usf", "scripts")
    check("mypy strict", r.returncode == 0)
    r = _run(root, python, "-m", "pytest", "tests", "-q")
    m = re.search(r"(\d+) passed", r.stdout)
    check("unit tests", r.returncode == 0, (m.group(0) if m else "no count"))
    r = _run(root, python, "scripts/tripwires.py", "skip-ban")
    check("skip-ban", r.returncode == 0, r.stdout.strip())
    r = _run(root, python, "scripts/tripwires.py", "deferral", "--base", base, "--head", "HEAD")
    check("deferral", r.returncode == 0, r.stdout.strip() or "clean")
    r = _run(root, python, "scripts/guard_protected_paths.py", "--base", base, "--head", "HEAD")
    check("protected-paths", r.returncode == 0, r.stdout.strip() or "clean")

    report_rel = manifest["report_path"]
    report_path = root / report_rel
    if report_path.exists():
        r = _run(root, python, "scripts/tripwires.py", "report", "--file", str(report_path))
        check("report", r.returncode == 0, r.stdout.strip() or "sections empty")
        report_text = report_path.read_text(encoding="utf-8")
    else:
        check("report", False, "missing: " + report_rel)
        report_text = ""

    diff = _run(root, "git", "diff", "--numstat", base + "..HEAD").stdout
    files: list[str] = []
    added_nontest = 0
    approver_files = _approver_files(manifest)
    base_files = set(_run(root, "git", "ls-tree", "-r", "--name-only", base).stdout.splitlines())
    for line in diff.splitlines():
        cells = line.split("\t")
        if len(cells) != 3:
            continue
        added, _deleted, path = cells
        if path in approver_files:
            continue
        # A package created with `prepare` from a stale base tag starts
        # at zero files; only files present in the base count as new.
        # (The manifest's base_tag is approver-owned and may name a tag
        # that only exists after the prep merge lands.)
        if path not in base_files:
            continue
        files.append(path)
        if not path.startswith("tests/") and added != "-":
            added_nontest += int(added)
    caps = manifest["caps"]
    detail_files = str(len(files)) + "/" + str(caps["max_files"])
    check("caps files", len(files) <= caps["max_files"], detail_files)
    check(
        "caps lines",
        added_nontest <= caps["max_added_lines_excluding_tests"],
        str(added_nontest) + "/" + str(caps["max_added_lines_excluding_tests"]),
    )
    bad_paths = []
    for path in files:
        ok_path = any(path == p or _with_slash(path, p) for p in manifest["writable_paths"])
        if not ok_path:
            bad_paths.append(path)
    check("writable-paths", not bad_paths, ",".join(bad_paths) or "all inside")

    staged = ""
    m = re.search(r"(?im)^proposed ledger entry\s*\n(.*)", report_text)
    if m:
        body = []
        for line in m.group(1).splitlines():
            if re.match(r"^#{1,6}\s", line.strip()):
                break
            body.append(line)
        staged = "\n".join(body).strip()
    check("ledger-text", bool(staged), "extracted" if staged else "missing section")
    staged_path = dispatch / ("STAGED_LEDGER_" + pkg_id + ".txt")
    with open(staged_path, "w", encoding="utf-8", newline="") as fh:
        fh.write(staged + "\n")

    tip = _run(root, "git", "rev-parse", "HEAD").stdout.strip()
    main_sha = _run(root, "git", "rev-parse", "main").stdout.strip()
    overall = all(ok for _, ok, _ in results)
    summary_lines = ["closeout " + pkg_id + ": " + ("PASS" if overall else "FAIL")]
    for name, ok, detail in results:
        verdict = "PASS " if ok else "FAIL "
        tail = " (" + detail + ")" if detail else ""
        summary_lines.append(verdict + name + tail)
    summary_lines.append("diff files=" + str(len(files)) + " added_nontest=" + str(added_nontest))
    summary_lines.append("files: " + ",".join(files))
    summary_lines.append("branch tip: " + tip + " main: " + main_sha + " cost: n/a")
    summary_lines.append("OVERALL: " + ("PASS" if overall else "FAIL"))
    summary = "\n".join(summary_lines) + "\n"
    with open(dispatch / ("SUMMARY_" + pkg_id + ".txt"), "w", encoding="utf-8", newline="") as fh:
        fh.write(summary)

    repo_win = str(root)
    approve_body = (
        "@echo off\r\ncd /d "
        + repo_win
        + "\r\npowershell -NoProfile -ExecutionPolicy Bypass -File scripts\\pkg-approve.ps1 "
        + pkg_id
        + "\r\n"
    )
    reject_body = approve_body.replace("pkg-approve", "pkg-reject")
    if overall:
        _write_state(dispatch, pkg_id, STATE_PASSED, tip)
        approve_cmd = dispatch / ("APPROVE_" + pkg_id + ".cmd")
        with open(approve_cmd, "w", encoding="utf-8", newline="") as fh:
            fh.write(approve_body)
        reject_cmd = dispatch / ("REJECT_" + pkg_id + ".cmd")
        with open(reject_cmd, "w", encoding="utf-8", newline="") as fh:
            fh.write(reject_body)
    else:
        _write_state(dispatch, pkg_id, STATE_BUILT, tip)
        reject_path = dispatch / ("REJECT_" + pkg_id + ".cmd")
        with open(reject_path, "w", encoding="utf-8", newline="") as fh:
            fh.write(reject_body)
        (dispatch / ("APPROVE_" + pkg_id + ".cmd")).unlink(missing_ok=True)
    try:
        import ctypes

        ctypes.windll.user32.OpenClipboard(0)
        ctypes.windll.user32.EmptyClipboard()
        data = summary.encode("utf-16-le")
        h = ctypes.windll.kernel32.GlobalAlloc(0x2002, len(data) + 2)
        buf = ctypes.windll.kernel32.GlobalLock(h)
        ctypes.memmove(buf, data, len(data))
        ctypes.windll.kernel32.GlobalUnlock(h)
        ctypes.windll.user32.SetClipboardData(13, h)
        ctypes.windll.user32.CloseClipboard()
    except Exception:
        pass
    print(summary)
    return 0 if overall else 1


def cmd_approve(args: argparse.Namespace) -> int:
    root = _root(args)
    dispatch = _dispatch(args)
    manifest = _load_manifest(root, args.id)
    pkg_id = manifest["id"]
    r = _run(root, "git", "checkout", manifest["branch"])
    if r.returncode != 0:
        print(r.stderr.strip(), file=sys.stderr)
        return 1
    summary_path = dispatch / ("SUMMARY_" + pkg_id + ".txt")
    staged_path = dispatch / ("STAGED_LEDGER_" + pkg_id + ".txt")
    if not summary_path.exists() or not staged_path.exists():
        print("missing summary or staged ledger; run closeout first", file=sys.stderr)
        return 1
    summary = summary_path.read_text(encoding="utf-8")
    if "OVERALL: PASS" not in summary:
        print("summary is not PASS; refusing", file=sys.stderr)
        return 1
    rec_tip = rec_main = ""
    for line in summary.splitlines():
        if line.startswith("branch tip: "):
            rec_tip = line.split("branch tip: ")[1].split()[0]
            rec_main = line.split("main: ")[1].split()[0]
    tip = _run(root, "git", "rev-parse", "HEAD").stdout.strip()
    main_sha = _run(root, "git", "rev-parse", "main").stdout.strip()
    cur_branch = _run(root, "git", "branch", "--show-current").stdout.strip()
    if cur_branch != manifest["branch"] or tip != rec_tip or main_sha != rec_main:
        print("tip/main mismatch; nothing changed", file=sys.stderr)
        return 1
    staged = staged_path.read_text(encoding="utf-8").strip()
    if not staged:
        print("staged ledger text empty", file=sys.stderr)
        return 1
    tmp = root / ("BUILD_STATE." + pkg_id + ".tmp.md")
    ledger = [sys.executable, "scripts/ledger.py"]
    try:
        shutil.copyfile(root / "BUILD_STATE.md", tmp)
        if staged.startswith("|"):
            sub = ["add-slice-row", "--row", staged]
        else:
            sub = ["add-dated", "--text", staged]
        r = _run(root, *(ledger + ["--file", str(tmp)] + sub))
        if r.returncode != 0:
            print("staged ledger does not apply: " + r.stderr.strip(), file=sys.stderr)
            return 1
    finally:
        tmp.unlink(missing_ok=True)
    r = _run(root, "git", "checkout", "main")
    if r.returncode != 0:
        print(r.stderr.strip(), file=sys.stderr)
        return 1
    r = _run(root, "git", "merge", "--ff-only", manifest["branch"])
    if r.returncode != 0:
        print(r.stderr.strip(), file=sys.stderr)
        return 1
    if staged.startswith("|"):
        r = _run(root, sys.executable, "scripts/ledger.py", "add-slice-row", "--row", staged)
    else:
        r = _run(root, sys.executable, "scripts/ledger.py", "add-dated", "--text", staged)
    if r.returncode != 0:
        print(r.stderr.strip(), file=sys.stderr)
        return 1
    _run(root, "git", "add", "BUILD_STATE.md")
    _run(root, "git", "commit", "-m", "ledger: " + pkg_id)
    _run(root, "git", "tag", manifest["tag"])
    _run(root, "git", "push", "origin", "main")
    _run(root, "git", "push", "origin", manifest["tag"])
    head = _run(root, "git", "rev-parse", "HEAD").stdout.strip()
    ls = _run(root, "git", "ls-remote", "origin", "main").stdout.strip().split()[0]
    match = str(head == ls)
    result = "APPROVE " + pkg_id + ": local=" + head + " remote=" + ls + " match=" + match
    res_path = dispatch / ("APPROVE_RESULT_" + pkg_id + ".txt")
    with open(res_path, "w", encoding="utf-8", newline="") as fh:
        fh.write(result + "\n")
    _write_state(dispatch, pkg_id, STATE_APPROVED, head)
    show_dialog = os.environ.get("USF_APPROVE_DIALOG", "") == "1"
    if show_dialog:
        try:
            import ctypes

            ctypes.windll.user32.MessageBoxW(
                0, result, "Approve", 0x00000000 | 0x00001000 | 0x00040000
            )
        except Exception:
            pass
    print(result)
    return 0 if head == ls else 1


def cmd_reject(args: argparse.Namespace) -> int:
    root = _root(args)
    dispatch = _dispatch(args)
    manifest = _load_manifest(root, args.id)
    _run(root, "git", "checkout", "main")
    _write_state(dispatch, manifest["id"], STATE_REJECTED, "")
    print("rejected " + manifest["id"] + "; branch " + manifest["branch"] + " left untouched")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="pkg.py")
    ap.add_argument("--root", default=None)
    ap.add_argument("--dispatch", default=None)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p_p = sub.add_parser("prepare")
    p_p.add_argument("id")
    sub.add_parser("status")
    p_c = sub.add_parser("closeout")
    p_c.add_argument("id")
    p_a = sub.add_parser("approve")
    p_a.add_argument("id")
    p_r = sub.add_parser("reject")
    p_r.add_argument("id")
    args = ap.parse_args(argv)
    if args.cmd == "prepare":
        return cmd_prepare(args)
    if args.cmd == "status":
        return cmd_status(args)
    if args.cmd == "closeout":
        return cmd_closeout(args)
    if args.cmd == "approve":
        return cmd_approve(args)
    if args.cmd == "reject":
        return cmd_reject(args)
    return 2


if __name__ == "__main__":
    sys.exit(main())

"""Approver ledger helper (stdlib only). Never touches git.

Usage:
  python scripts/ledger.py next-ruling [--file PATH]
  python scripts/ledger.py add-ruling --text "..." [--file PATH]
  python scripts/ledger.py add-dated --text "..." [--file PATH]
  python scripts/ledger.py check [--file PATH]
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

DEFAULT_FILE = Path(__file__).resolve().parents[1] / "BUILD_STATE.md"
SIZE_LIMIT = 100000

_RULING_RE = re.compile(r"^- Ruling (\d+):", re.MULTILINE)
_DATED_RE = re.compile(r"^- (\d{4}-\d{2}-\d{2}):")


def _today() -> str:
    from datetime import date

    return date.today().isoformat()


def _read(path: Path) -> str:
    with open(path, encoding="utf-8", newline="") as fh:
        return fh.read()


def _next_ruling_number(text: str) -> int:
    nums = [int(m.group(1)) for m in _RULING_RE.finditer(text)]
    return (max(nums) + 1) if nums else 1


def cmd_next_ruling(path: Path) -> int:
    print(_next_ruling_number(_read(path)))
    return 0


def _guard_text(text: str) -> str | None:
    try:
        text.encode("ascii")
    except UnicodeEncodeError:
        return "refusing non-ASCII input"
    return None


def _atomic_append_line(path: Path, line: str) -> int:
    original = _read(path)
    if not line.endswith("\n"):
        line += "\n"
    candidate = original + line
    if len(candidate.encode("utf-8")) > SIZE_LIMIT:
        print("refusing write: result would exceed 100000 bytes", file=sys.stderr)
        return 1
    with open(path, "w", encoding="utf-8", newline="") as fh:
        fh.write(candidate)
    after = _read(path)
    if after != candidate:
        with open(path, "w", encoding="utf-8", newline="") as fh:
            fh.write(original)
        print("write verification failed; restored", file=sys.stderr)
        return 1
    if line.strip() not in after:
        with open(path, "w", encoding="utf-8", newline="") as fh:
            fh.write(original)
        print("write verification failed; restored", file=sys.stderr)
        return 1
    print(line.strip())
    return 0


def cmd_add_ruling(path: Path, text: str) -> int:
    problem = _guard_text(text)
    if problem:
        print(problem, file=sys.stderr)
        return 1
    n = _next_ruling_number(_read(path))
    return _atomic_append_line(path, "- Ruling " + str(n) + ": " + text.strip())


def cmd_add_dated(path: Path, text: str) -> int:
    problem = _guard_text(text)
    if problem:
        print(problem, file=sys.stderr)
        return 1
    t = text.strip()
    if t.startswith("- "):
        t = t[2:].strip()
    line = "- " + t if _DATED_RE.match("- " + t) else "- " + _today() + ": " + t
    return _atomic_append_line(path, line)


def cmd_add_slice_row(path: Path, row: str) -> int:
    problem = _guard_text(row)
    if problem:
        print(problem, file=sys.stderr)
        return 1
    t = row.strip()
    if not (t.startswith("|") and t.endswith("|")):
        print("refusing: row must start and end with |", file=sys.stderr)
        return 1
    text = _read(path)
    widths = set()
    for line in text.split("\n"):
        if line.startswith("|") and "---" not in line:
            widths.add(len([c.strip() for c in line.split("|")]))
    if len([c.strip() for c in t.split("|")]) not in widths:
        print("refusing: row column count differs from ledger rows", file=sys.stderr)
        return 1
    return _atomic_append_line(path, t)


def cmd_check(path: Path) -> int:
    with open(path, "rb") as fh:
        raw = fh.read()
    try:
        text = raw.decode("ascii")
    except UnicodeDecodeError:
        print("FAIL: non-ASCII bytes present", file=sys.stderr)
        return 1
    if len(raw) >= SIZE_LIMIT:
        print("FAIL: size " + str(len(raw)) + " >= 100000", file=sys.stderr)
        return 1
    tags = subprocess.run(
        ["git", "tag", "--list"], capture_output=True, text=True, check=False
    ).stdout.split()
    bad = []
    for line in text.split("\n"):
        if line.startswith("|") and "Slice" not in line and "---" not in line:
            cells = [c.strip() for c in line.split("|")]
            if len(cells) > 4:
                tag = cells[4]
                if tag and tag not in tags and tag not in ("all green", "-"):
                    bad.append(tag)
    if bad:
        print("FAIL: slice-row tags missing from git: " + ", ".join(bad), file=sys.stderr)
        return 1
    print("OK: ascii, size " + str(len(raw)) + ", " + str(len(tags)) + " tags")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="ledger.py")
    ap.add_argument("--file", default=str(DEFAULT_FILE))
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("next-ruling")
    p_r = sub.add_parser("add-ruling")
    p_r.add_argument("--text", required=True)
    p_d = sub.add_parser("add-dated")
    p_d.add_argument("--text", required=True)
    p_s = sub.add_parser("add-slice-row")
    p_s.add_argument("--row", required=True)
    sub.add_parser("check")
    args = ap.parse_args(argv)
    path = Path(args.file)
    if args.cmd == "next-ruling":
        return cmd_next_ruling(path)
    if args.cmd == "add-ruling":
        return cmd_add_ruling(path, args.text)
    if args.cmd == "add-dated":
        return cmd_add_dated(path, args.text)
    if args.cmd == "add-slice-row":
        return cmd_add_slice_row(path, args.row)
    if args.cmd == "check":
        return cmd_check(path)
    return 2


if __name__ == "__main__":
    sys.exit(main())

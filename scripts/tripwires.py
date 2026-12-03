"""Approver tripwires (stdlib only). Exit nonzero on any hit.

Subcommands:
  skip-ban   [--allow FILE]  scan tests/ and acceptance/ for skip/xfail markers
  deferral   [--base REF --head REF]  name-based DEFERRED.md check on changed paths
  report     --file PATH  fail when open-questions/assumptions sections are non-empty
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

SKIP_PATTERNS = [
    "pytest.mark.skip",
    "pytest.mark.skipif",
    "pytest.mark.xfail",
    "pytest.skip(",
    "pytest.xfail(",
    "pytest.importorskip(",
    "unittest.skip",
]

_EMPTY_WORDS = {"none", "empty", "n/a", "na", "-"}


def _iter_py_files(*roots: Path) -> list[Path]:
    out: list[Path] = []
    for root in roots:
        if root.is_dir():
            out.extend(sorted(root.rglob("*.py")))
    return out


def cmd_skip_ban(allow: Path | None) -> int:
    allowed: set[str] = set()
    if allow is not None and allow.exists():
        allowed = {
            line.strip() for line in allow.read_text(encoding="utf-8").splitlines() if line.strip()
        }
    hits: list[str] = []
    for path in _iter_py_files(ROOT / "tests", ROOT / "acceptance"):
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except (OSError, UnicodeDecodeError):
            continue
        for i, line in enumerate(lines, 1):
            for pat in SKIP_PATTERNS:
                if pat in line:
                    hit = path.relative_to(ROOT).as_posix() + ":" + str(i)
                    if hit not in allowed:
                        hits.append(hit + " " + pat)
    for hit in hits:
        print(hit)
    return 1 if hits else 0


def _deferred_names() -> list[str]:
    names: list[str] = []
    doc = ROOT / "docs" / "DEFERRED.md"
    if not doc.exists():
        return names
    for line in doc.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line.startswith("|") and "Deferred item" not in line and "---" not in line:
            cells = [c.strip() for c in line.split("|")]
            if len(cells) > 1 and cells[1]:
                names.append(cells[1].lower())
    return names


def _deferral_hits(names: list[str], paths: list[str]) -> list[str]:
    hits = []
    for name in names:
        first_word = name.split()[0]
        for p in paths:
            if first_word in p.replace("-", " ").replace("_", " ").replace("/", " "):
                hits.append(p + " matches deferred item: " + name)
    return hits


def cmd_deferral(base: str | None, head: str) -> int:
    if base:
        out = subprocess.run(
            ["git", "diff", "--name-only", base, head],
            capture_output=True,
            text=True,
            check=False,
            cwd=ROOT,
        ).stdout
        paths = [p.strip().lower() for p in out.splitlines() if p.strip()]
    else:
        out = subprocess.run(
            ["git", "status", "--porcelain"],
            capture_output=True,
            text=True,
            check=False,
            cwd=ROOT,
        ).stdout
        paths = [p[3:].strip().lower() for p in out.splitlines() if p.strip()]
    hits = _deferral_hits(_deferred_names(), paths)
    for hit in hits:
        print(hit)
    return 1 if hits else 0


_REPORT_SECTIONS = (
    "files changed",
    "tests run",
    "deviations",
    "open questions",
    "assumptions",
    "proposed ledger entry",
)


def _section_empty(text: str, heading: str) -> bool:
    lines = text.splitlines()
    start = None
    for i, line in enumerate(lines):
        if line.strip().lower() == heading:
            start = i
            break
    if start is None:
        return True
    body = []
    for line in lines[start + 1 :]:
        stripped = line.strip()
        if re.match(r"^#{1,6}\s", stripped):
            break
        if stripped.lower() in _REPORT_SECTIONS:
            break
        body.append(line)
    content = " ".join(b.strip().lower() for b in body if b.strip())
    content = re.sub(r"[*_`~]", "", content).strip()
    return content in _EMPTY_WORDS or content == ""


def cmd_report(path: Path) -> int:
    text = path.read_text(encoding="utf-8")
    bad = []
    if not _section_empty(text, "open questions"):
        bad.append("open questions section is not empty")
    if not _section_empty(text, "assumptions"):
        bad.append("assumptions section is not empty")
    for b in bad:
        print(b)
    return 1 if bad else 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="tripwires.py")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p_skip = sub.add_parser("skip-ban")
    p_skip.add_argument("--allow", default=None)
    p_def = sub.add_parser("deferral")
    p_def.add_argument("--base", default=None)
    p_def.add_argument("--head", default="HEAD")
    p_rep = sub.add_parser("report")
    p_rep.add_argument("--file", required=True)
    args = ap.parse_args(argv)
    if args.cmd == "skip-ban":
        return cmd_skip_ban(Path(args.allow) if args.allow else None)
    if args.cmd == "deferral":
        return cmd_deferral(args.base, args.head)
    if args.cmd == "report":
        return cmd_report(Path(args.file))
    return 2


if __name__ == "__main__":
    sys.exit(main())

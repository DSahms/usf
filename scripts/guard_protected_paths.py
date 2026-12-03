"""Protected-path guard for slice diffs.

Compares two git refs and fails when the diff touches a protected path
or adds a dependency to ``pyproject.toml``.

Usage: ``python scripts/guard_protected_paths.py --base <ref> --head <ref>``

Exit 0 when clean. Exit 1 (printing one offending path per line) when the
diff touches a protected path or adds a dependency line.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
import tomllib

PROTECTED_DIRS = ("acceptance/", "contracts/", "docs/adr/")
PROTECTED_FILES = frozenset(
    {
        "transitions.yaml",
        "BUILD_STATE.md",
        "docs/DEFERRED.md",
        "docs/UI_CONVENTIONS.md",
        "docs/interface-snapshot.json",
        "CONVENTIONS.md",
        "README.md",
        ".gitignore",
        "pyproject.toml",
    }
)
MIGRATIONS_PREFIX = "alembic/versions/"


def _git(args: list[str]) -> str:
    result = subprocess.run(["git", *args], capture_output=True, text=True, check=False)
    if result.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed: {result.stderr.strip()}")
    return result.stdout


def _changed_paths(base: str, head: str) -> list[str]:
    out = _git(["diff", "--name-status", "--no-renames", base, head])
    paths: list[str] = []
    for line in out.splitlines():
        parts = line.split("\t")
        if len(parts) >= 2 and parts[1]:
            paths.append(parts[1])
    return paths


def _paths_at_ref(ref: str, prefix: str) -> set[str]:
    out = _git(["ls-tree", "-r", "--name-only", ref, "--", prefix])
    return {line for line in out.splitlines() if line}


def _is_protected(path: str, base_migrations: set[str]) -> bool:
    if path in PROTECTED_FILES:
        return True
    for protected_dir in PROTECTED_DIRS:
        if path == protected_dir.rstrip("/") or path.startswith(protected_dir):
            return True
    return path in base_migrations


def _canonical_name(dep: str) -> str:
    head = dep.split(";")[0].strip()
    if "[" in head:
        head = head.split("[")[0]
    for sep in (" ", "=", "<", ">", "!", "~"):
        if sep in head:
            head = head.split(sep)[0]
            break
    return head.strip().lower()


def _dependency_names(ref: str) -> set[str]:
    try:
        text = _git(["show", f"{ref}:pyproject.toml"])
    except RuntimeError:
        return set()
    project = tomllib.loads(text).get("project", {})
    names: set[str] = set()
    for dep in project.get("dependencies", []):
        names.add(_canonical_name(dep))
    optional = project.get("optional-dependencies", {})
    for group in optional.values():
        for dep in group:
            names.add(_canonical_name(dep))
    return names


def find_violations(base: str, head: str) -> list[str]:
    """Return one entry per offending path; empty when the diff is clean."""
    violations: list[str] = []
    base_migrations = _paths_at_ref(base, MIGRATIONS_PREFIX)
    for path in _changed_paths(base, head):
        if _is_protected(path, base_migrations):
            violations.append(path)
    added = _dependency_names(head) - _dependency_names(base)
    for name in sorted(added):
        violations.append(f"pyproject.toml (new dependency: {name})")
    seen: set[str] = set()
    unique: list[str] = []
    for violation in violations:
        if violation not in seen:
            seen.add(violation)
            unique.append(violation)
    return unique


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Fail when a slice diff touches a protected path.")
    parser.add_argument("--base", required=True, help="Base git ref (e.g. v0.0).")
    parser.add_argument("--head", required=True, help="Head git ref (e.g. HEAD).")
    args = parser.parse_args(argv)
    violations = find_violations(args.base, args.head)
    for violation in violations:
        print(violation)
    return 1 if violations else 0


if __name__ == "__main__":
    sys.exit(main())

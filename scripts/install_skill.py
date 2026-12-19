#!/usr/bin/env python3
"""Install the folia-migrator skill into Claude Code or OpenCode.

Standard library only. Copies SKILL.md plus the repository's scripts/ and
references/ into the computed destination. Never writes outside that
destination. Existing files are overwritten; nothing else is removed.

Usage:
    python scripts/install_skill.py --target claude-code --scope project
    python scripts/install_skill.py --target all --scope global --dry-run
"""
from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

SKILL_NAME = "folia-migrator"
TARGETS = ("claude-code", "opencode")


def destinations(target: str, scope: str, repo_root: Path) -> list[Path]:
    home = Path.home()
    if scope == "project":
        claude = repo_root / ".claude" / "skills" / SKILL_NAME
        opencode = repo_root / ".opencode" / "skills" / SKILL_NAME
    else:
        claude = home / ".claude" / "skills" / SKILL_NAME
        opencode = home / ".config" / "opencode" / "skills" / SKILL_NAME

    result: list[Path] = []
    if target in {"claude-code", "all"}:
        result.append(claude)
    if target in {"opencode", "all"}:
        result.append(opencode)
    # Optional shared location: only when the repository already uses .agents.
    if target == "all" and scope == "project" and (repo_root / ".agents").is_dir():
        result.append(repo_root / ".agents" / "skills" / SKILL_NAME)
    return result


def files_to_copy(repo_root: Path) -> list[tuple[Path, Path]]:
    """Return (source, relative destination) pairs."""
    skill_file = repo_root / "skills" / SKILL_NAME / "SKILL.md"
    if not skill_file.is_file():
        raise FileNotFoundError(f"skill source not found: {skill_file}")
    pairs: list[tuple[Path, Path]] = [(skill_file, Path("SKILL.md"))]
    for name in ("scripts", "references"):
        directory = repo_root / name
        if not directory.is_dir():
            continue
        for source in sorted(directory.rglob("*")):
            if source.is_file():
                pairs.append((source, name / source.relative_to(directory)))
    return pairs


def install(repo_root: Path, target: str, scope: str, dry_run: bool) -> int:
    try:
        pairs = files_to_copy(repo_root)
    except FileNotFoundError as exc:
        print(str(exc), file=sys.stderr)
        return 2

    for destination in destinations(target, scope, repo_root):
        print(f"{'would install' if dry_run else 'installing'} {SKILL_NAME} -> {destination}")
        if dry_run:
            continue
        for source, relative in pairs:
            output = destination / relative
            output.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, output)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Install folia-migrator into a skill directory.")
    parser.add_argument("--target", choices=(*TARGETS, "all"), default="all")
    parser.add_argument("--scope", choices=("project", "global"), default="project")
    parser.add_argument("--repo-root", type=Path, default=Path("."))
    parser.add_argument("--dry-run", action="store_true", help="Print destinations without writing")
    args = parser.parse_args(argv)

    repo_root = args.repo_root.resolve()
    if not repo_root.is_dir():
        print(f"repository root not found: {repo_root}", file=sys.stderr)
        return 2
    return install(repo_root, args.target, args.scope, args.dry_run)


if __name__ == "__main__":
    raise SystemExit(main())

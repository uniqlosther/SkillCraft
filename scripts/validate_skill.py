#!/usr/bin/env python3
"""Validate a SKILL.md file: frontmatter, name, description, body, resources.

Standard library only. Exit 0 when valid, 1 when invalid, 2 on bad arguments.

Usage:
    python scripts/validate_skill.py <skill-dir-or-SKILL.md>
    python scripts/validate_skill.py . --root-skill

--root-skill skips the "name matches parent directory" rule for a repository
root SKILL.md whose parent folder is not the skill name.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
MAX_DESCRIPTION = 1024
MAX_BODY_LINES = 500
DESCRIPTION_MARKERS = ("Use when", "Use for")


def parse_frontmatter(text: str) -> tuple[dict[str, str], list[str], list[str]]:
    """Return (fields, body_lines, errors). Frontmatter must start on line 1."""
    lines = text.splitlines()
    errors: list[str] = []
    if not lines or lines[0].strip() != "---":
        return {}, lines, ["frontmatter must start on line 1 with ---"]
    try:
        end = next(index for index in range(1, len(lines)) if lines[index].strip() == "---")
    except StopIteration:
        return {}, lines, ["frontmatter is missing its closing ---"]

    fields: dict[str, str] = {}
    for number, line in enumerate(lines[1:end], start=2):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if line[:1].isspace() or ":" not in line:
            errors.append(f"line {number}: expected 'key: value', got {line!r}")
            continue
        key, value = line.split(":", 1)
        key = key.strip()
        value = value.strip()
        if key in fields:
            errors.append(f"line {number}: duplicate key {key!r}")
        fields[key] = value
    return fields, lines[end + 1 :], errors


def check_resources(root: Path) -> list[str]:
    errors: list[str] = []
    for name in ("scripts", "references"):
        directory = root / name
        if directory.is_dir() and not any(path.is_file() for path in directory.rglob("*")):
            errors.append(f"{name}/ exists but contains no files")
    return errors


def is_repo_root(path: Path) -> bool:
    """True when path.parent is a SkillCraft repository root."""
    parent = path.parent
    return (parent / ".claude-plugin" / "plugin.json").is_file() or (
        parent / "skills" / "skillcraft" / "SKILL.md"
    ).is_file()


def validate(path: Path, root_skill: bool = False) -> list[str]:
    if path.is_dir():
        path = path / "SKILL.md"
    if not path.is_file():
        return [f"SKILL.md not found: {path}"]

    if is_repo_root(path):
        root_skill = True

    text = path.read_text(encoding="utf-8")
    fields, body, errors = parse_frontmatter(text)

    name = fields.get("name", "")
    if not name:
        errors.append("frontmatter is missing 'name'")
    else:
        if not NAME_RE.fullmatch(name):
            errors.append(f"name {name!r} must match {NAME_RE.pattern}")
        if not 4 <= len(name) <= 64:
            errors.append(f"name must be 4-64 characters, got {len(name)}")
        if not root_skill and path.parent.name != name:
            errors.append(f"name {name!r} does not match parent directory {path.parent.name!r}")

    description = fields.get("description", "")
    if not description:
        errors.append("frontmatter is missing 'description'")
    else:
        if len(description) > MAX_DESCRIPTION:
            errors.append(f"description must be at most {MAX_DESCRIPTION} characters, got {len(description)}")
        if not any(marker in description for marker in DESCRIPTION_MARKERS):
            errors.append("description must contain 'Use when' or 'Use for'")

    body_lines = len(body)
    if body_lines > MAX_BODY_LINES:
        errors.append(f"body must be at most {MAX_BODY_LINES} lines, got {body_lines}")

    errors.extend(check_resources(path.parent))
    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate a SKILL.md file.")
    parser.add_argument("path", type=Path, help="Skill directory or SKILL.md path")
    parser.add_argument(
        "--root-skill",
        action="store_true",
        help="Skip the parent-directory name check for a repository root SKILL.md",
    )
    args = parser.parse_args(argv)

    errors = validate(args.path, root_skill=args.root_skill)
    if errors:
        for error in errors:
            print(f"FAIL {args.path}: {error}", file=sys.stderr)
        return 1
    print(f"OK {args.path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

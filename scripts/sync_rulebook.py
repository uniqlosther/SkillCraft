#!/usr/bin/env python3
"""Synchronize rule tables with the RULES dict from analyze.py.

RULES is the single source of truth for rule IDs, severities, titles,
remediation text, and automated/manual flags. Each family table is
rewritten between MARKER comments. On first run, when markers are absent,
the existing per-family table is wrapped in markers before replacement.
"""
from __future__ import annotations

import difflib
import re
import sys
from pathlib import Path

from analyze import RULES

ROOT = Path(__file__).resolve().parent.parent
TARGETS = (
    "SKILL.md",
    "skills/skillcraft/SKILL.md",
)

REFERENCE_TARGETS = {
    "references/architecture-patterns.md": "architecture",
    "references/performance-playbook.md": "performance",
    "references/gui-patterns.md": "gui",
    "references/color-and-text.md": "color",
    "references/security-checklist.md": "security",
    "references/stability-checklist.md": "stability",
}

FAMILY_ORDER = (
    "folia",
    "architecture",
    "performance",
    "gui",
    "color",
    "security",
    "stability",
)

FAMILY_PREFIX = {
    "folia": "FOLIA",
    "architecture": "ARCH",
    "performance": "PERF",
    "gui": "GUI",
    "color": "COLOR",
    "security": "SEC",
    "stability": "STAB",
}

SKILL_HEADER = "| ID | severity | title | detection/fix summary | [A]/[M] |"
REFERENCE_HEADER = "| ID | Sev | Title | Fix | Flag |"

TABLE_BLOCK_RE = re.compile(r"(?:^\|[^\n]*\|[ \t]*$\n?)+", re.MULTILINE)


def escape_cell(value: object) -> str:
    """Escape text for a single Markdown table cell."""
    return str(value).replace("|", "\\|").replace("\r\n", " ").replace("\n", " ")


def sorted_family_rules(family: str) -> list[tuple[str, dict]]:
    """Return (rule_id, rule) pairs for one family in numeric order."""
    prefix = FAMILY_PREFIX[family]
    pairs = [
        (rule_id, rule)
        for rule_id, rule in RULES.items()
        if rule.get("family") == family
    ]
    for rule_id, _ in pairs:
        if not re.fullmatch(rf"{prefix}\d+", rule_id):
            raise ValueError(
                f"Rule {rule_id} has family {family!r} but does not match prefix {prefix}"
            )
    pairs.sort(key=lambda pair: int(pair[0][len(prefix):]))
    if not pairs:
        raise ValueError(f"No rules found for family {family!r}")
    return pairs


def generate_table(family: str, header: str = SKILL_HEADER) -> str:
    """Render the Markdown table for one family from RULES."""
    lines = [
        header,
        "|---|---|---|---|---|",
    ]
    for rule_id, rule in sorted_family_rules(family):
        flag = "[A]" if rule.get("automated") else "[M]"
        cells = (
            rule_id,
            rule.get("severity", ""),
            rule.get("title", ""),
            rule.get("remediation", ""),
            flag,
        )
        lines.append("| " + " | ".join(escape_cell(cell) for cell in cells) + " |")
    return "\n".join(lines)


def find_family_table(text: str, prefix: str) -> re.Match | None:
    """Locate the existing Markdown table whose rows use this family prefix."""
    row_re = re.compile(
        rf"^\|\s*`?{re.escape(prefix)}\d+`?\s*\|", re.MULTILINE
    )
    for match in TABLE_BLOCK_RE.finditer(text):
        if row_re.search(match.group(0)):
            return match
    return None


def sync_text(
    text: str,
    label: str,
    families: tuple[str, ...] = FAMILY_ORDER,
    header: str = SKILL_HEADER,
) -> str:
    """Return text with the requested family tables replaced from RULES."""
    for family in families:
        prefix = FAMILY_PREFIX[family]
        start = f"<!-- RULEBOOK:{prefix}:START -->"
        end = f"<!-- RULEBOOK:{prefix}:END -->"
        block = f"{start}\n{generate_table(family, header)}\n{end}"
        marker_re = re.compile(
            re.escape(start) + r".*?" + re.escape(end), re.DOTALL
        )
        if marker_re.search(text):
            text = marker_re.sub(lambda _match: block, text, count=1)
            continue

        table_match = find_family_table(text, prefix)
        if table_match is None:
            raise ValueError(
                f"Could not find a {family} table or RULEBOOK markers in {label}"
            )
        old = table_match.group(0)
        replacement = block
        if old.endswith("\n"):
            replacement += "\n"
        text = text[: table_match.start()] + replacement + text[table_match.end() :]
    return text


def read_markdown(path: Path) -> tuple[str, str]:
    """Read UTF-8 Markdown, returning LF-normalized text and its newline style."""
    raw = path.read_bytes().decode("utf-8")
    newline = "\r\n" if "\r\n" in raw else "\n"
    return raw.replace("\r\n", "\n"), newline


def write_markdown(path: Path, text: str, newline: str) -> None:
    """Write UTF-8 Markdown using the file's original newline style."""
    path.write_bytes(text.replace("\n", newline).encode("utf-8"))


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    check_mode = "--check" in args
    changed: list[tuple[str, Path, str, str, str]] = []

    for relative in TARGETS:
        path = ROOT / relative
        current, newline = read_markdown(path)
        synced = sync_text(current, relative)
        if synced != current:
            changed.append((relative, path, current, synced, newline))

    for relative, family in REFERENCE_TARGETS.items():
        path = ROOT / relative
        current, newline = read_markdown(path)
        synced = sync_text(
            current, relative, families=(family,), header=REFERENCE_HEADER
        )
        if synced != current:
            changed.append((relative, path, current, synced, newline))

    if check_mode:
        if not changed:
            print("Rulebook tables are in sync.")
            return 0
        for relative, _path, current, synced, _newline in changed:
            diff = difflib.unified_diff(
                current.splitlines(keepends=True),
                synced.splitlines(keepends=True),
                fromfile=f"a/{relative}",
                tofile=f"b/{relative}",
            )
            sys.stdout.writelines(diff)
        print(
            f"Rulebook drift detected in {len(changed)} file(s). "
            "Run: python scripts/sync_rulebook.py"
        )
        return 1

    for relative, path, _current, synced, newline in changed:
        write_markdown(path, synced, newline)
        print(f"Updated {relative}")
    if not changed:
        print("Rulebook tables are already in sync.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

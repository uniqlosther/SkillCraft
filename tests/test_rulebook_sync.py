"""Tests that SKILL.md and reference rule tables match the analyzer's RULES dict."""

from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from analyze import RULES  # noqa: E402

SKILL_FILES = (
    ROOT / "SKILL.md",
    ROOT / "skills" / "skillcraft" / "SKILL.md",
)

REFERENCE_FILES = {
    "references/architecture-patterns.md": "architecture",
    "references/performance-playbook.md": "performance",
    "references/gui-patterns.md": "gui",
    "references/color-and-text.md": "color",
    "references/security-checklist.md": "security",
    "references/stability-checklist.md": "stability",
}

ROW_RE = re.compile(r"^\|\s*([A-Z]+\d+)\s*\|")
CELL_SPLIT_RE = re.compile(r"(?<!\\)\|")


def parse_rule_rows(path: Path) -> tuple[dict[str, dict[str, str]], list[str]]:
    """Parse rulebook rows from one SKILL.md, returning rows and duplicate IDs."""
    rows: dict[str, dict[str, str]] = {}
    duplicates: list[str] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        match = ROW_RE.match(line)
        if not match:
            continue
        cells = [cell.strip().replace("\\|", "|") for cell in CELL_SPLIT_RE.split(line.strip())[1:-1]]
        rule_id = cells[0]
        if rule_id in rows:
            duplicates.append(rule_id)
        rows[rule_id] = {
            "severity": cells[1],
            "title": cells[2],
            "fix": cells[3],
            "flag": cells[4],
        }
    return rows, duplicates


def test_rules_total_is_131() -> None:
    assert len(RULES) == 131


@pytest.mark.parametrize("path", SKILL_FILES, ids=lambda p: str(p.relative_to(ROOT)))
def test_skill_tables_match_rules(path: Path) -> None:
    rows, duplicates = parse_rule_rows(path)
    assert duplicates == []
    assert len(rows) == 131
    assert len(rows) == len(RULES)
    assert set(rows) == set(RULES)
    for rule_id, rule in RULES.items():
        assert rows[rule_id]["severity"] == rule["severity"], rule_id
        assert rows[rule_id]["title"] == rule["title"], rule_id
        expected_flag = "[A]" if rule["automated"] else "[M]"
        assert rows[rule_id]["flag"] == expected_flag, rule_id
        assert rows[rule_id]["fix"] == rule["remediation"], rule_id


@pytest.mark.parametrize("relative", sorted(REFERENCE_FILES), ids=lambda p: p)
def test_reference_table_matches_rules(relative: str) -> None:
    path = ROOT / relative
    family = REFERENCE_FILES[relative]
    text = path.read_text(encoding="utf-8")
    expected_ids = {
        rule_id for rule_id, rule in RULES.items() if rule.get("family") == family
    }
    prefix = next(iter(expected_ids))[: -len("001")]
    assert f"<!-- RULEBOOK:{prefix}:START -->" in text
    assert f"<!-- RULEBOOK:{prefix}:END -->" in text
    assert "| ID | Sev | Title | Fix | Flag |" in text
    rows, duplicates = parse_rule_rows(path)
    assert duplicates == []
    assert set(rows) == expected_ids
    for rule_id in expected_ids:
        rule = RULES[rule_id]
        assert rows[rule_id]["severity"] == rule["severity"], rule_id
        assert rows[rule_id]["title"] == rule["title"], rule_id
        assert rows[rule_id]["fix"] == rule["remediation"], rule_id
        expected_flag = "[A]" if rule["automated"] else "[M]"
        assert rows[rule_id]["flag"] == expected_flag, rule_id

"""CLI tests for the SkillCraft analyzer audit interface."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ANALYZE = ROOT / "scripts" / "analyze.py"
BAD = ROOT / "fixtures" / "bad-plugins"
FIXTURE = BAD / "missing-permission"
CLEAN = ROOT / "fixtures" / "clean-plugins"


def run(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(ANALYZE), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )


class AuditCliTests:
    def test_findings_exit_one_and_json_shape(self) -> None:
        result = run(str(FIXTURE), "--format", "json")
        assert result.returncode == 1
        findings = json.loads(result.stdout)
        assert findings
        assert set(findings[0]) >= {
            "rule",
            "severity",
            "file",
            "line",
            "snippet",
            "message",
            "fix",
            "automated",
        }

    def test_clean_fixture_exits_zero(self) -> None:
        result = run(str(CLEAN), "--format", "json")
        assert result.returncode == 0
        assert json.loads(result.stdout) == []

    def test_missing_directory_exits_two(self) -> None:
        result = run(str(ROOT / "fixtures" / "does-not-exist"))
        assert result.returncode == 2

    def test_bad_usage_exits_two(self) -> None:
        result = run(str(FIXTURE), "--severity", "not-a-severity")
        assert result.returncode == 2

    def test_markdown_and_summary_output(self) -> None:
        markdown = run(str(FIXTURE), "--format", "markdown")
        assert markdown.returncode == 1
        assert "SEC001" in markdown.stdout
        summary = run(str(FIXTURE), "--summary")
        assert summary.returncode == 1
        assert "SEC001" in summary.stdout

    def test_category_filter_narrows_findings(self) -> None:
        result = run(str(FIXTURE), "--format", "json", "--category", "security")
        assert result.returncode == 1
        assert all(item["rule"].startswith("SEC") for item in json.loads(result.stdout))
        empty = run(str(FIXTURE), "--format", "json", "--category", "gui")
        assert empty.returncode == 0
        assert json.loads(empty.stdout) == []

    def test_severity_filter_narrows_findings(self) -> None:
        result = run(str(FIXTURE), "--format", "json", "--severity", "high")
        assert result.returncode == 1
        assert all(item["severity"] == "high" for item in json.loads(result.stdout))
        empty = run(str(FIXTURE), "--format", "json", "--severity", "low")
        assert empty.returncode == 0
        assert json.loads(empty.stdout) == []

from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import analyze  # noqa: E402

BAD = ROOT / "fixtures" / "bad-plugins"

EXPECTED = {
    "missing-folia-flag": {"FOLIA001"},
    "legacy-scheduler": {"FOLIA002"},
    "sync-teleport": {"FOLIA003"},
    "zero-delay": {"FOLIA004"},
    "shared-state": {"FOLIA005"},
    "missing-platform-fallback": {"FOLIA006"},
    "scattered-schedulers": {"FOLIA007"},
    "entity-validity": {"FOLIA010"},
    "missing-permission": {"SEC001", "SEC007"},
    "unsafe-input": {"SEC002"},
    "nms-access": {"FOLIA008"},
    "hot-event": {"FOLIA009"},
    "hardcoded-secret": {"SEC003"},
    "sql-injection": {"SEC004"},
    "ssrf": {"SEC005"},
    "auth-bypass": {"SEC006"},
}


def rules_for(name: str) -> set[str]:
    return {finding.rule for finding in analyze.scan_plugin((BAD / name).resolve())}


class BadFixtureTests(unittest.TestCase):
    def test_every_bad_fixture_has_expected_rule(self) -> None:
        for name, expected in EXPECTED.items():
            with self.subTest(name=name):
                found = rules_for(name)
                self.assertTrue(expected.issubset(found), f"{name}: expected {expected}, got {found}")

    def test_bad_fixture_count_and_every_fixture_considered(self) -> None:
        dirs = {p.name for p in BAD.iterdir() if p.is_dir()}
        self.assertEqual(dirs, set(EXPECTED))

    def test_findings_have_relative_paths_and_remediation(self) -> None:
        findings = analyze.scan_plugin((BAD / "legacy-scheduler").resolve())
        self.assertTrue(findings)
        for finding in findings:
            self.assertFalse(Path(finding.file).is_absolute())
            self.assertNotIn("\\", finding.file)
            self.assertGreaterEqual(finding.line, 1)
            self.assertTrue(finding.remediation)
            self.assertTrue(finding.severity)


class CleanFixtureTests(unittest.TestCase):
    def test_clean_plugin_has_zero_findings(self) -> None:
        findings = analyze.scan_plugin((ROOT / "fixtures" / "clean-plugin").resolve())
        self.assertEqual(findings, [], [f"{f.rule} {f.file}:{f.line}" for f in findings])

    def test_converted_example_has_zero_findings(self) -> None:
        findings = analyze.scan_plugin((ROOT / "fixtures" / "converted-example").resolve())
        self.assertEqual(findings, [], [f"{f.rule} {f.file}:{f.line}" for f in findings])


class RenderingTests(unittest.TestCase):
    def test_summary_counts(self) -> None:
        target = (BAD / "missing-permission").resolve()
        report = analyze.summarize(analyze.scan_plugin(target), target)
        self.assertEqual(report["finding_count"], 2)
        self.assertEqual(report["rule_counts"], {"SEC001": 1, "SEC007": 1})
        self.assertTrue(all(item["rule"] in analyze.RULES for item in report["findings"]))

    def test_markdown_clean_message(self) -> None:
        report = {"target": "x", "finding_count": 0, "rule_counts": {}, "findings": []}
        text = analyze.to_markdown(report)
        self.assertIn("No static findings", text)
        self.assertIn("not runtime proof", text)

    def test_cli_exit_codes_and_json(self) -> None:
        script = ROOT / "scripts" / "analyze.py"
        bad = subprocess.run(
            [sys.executable, str(script), str(BAD / "hot-event"), "--format", "json"],
            capture_output=True, text=True, encoding="utf-8", check=False,
        )
        self.assertEqual(bad.returncode, 1, bad.stderr)
        data = json.loads(bad.stdout)
        self.assertEqual(data["rule_counts"], {"FOLIA009": 1})

        clean = subprocess.run(
            [sys.executable, str(script), str(ROOT / "fixtures" / "clean-plugin")],
            capture_output=True, text=True, encoding="utf-8", check=False,
        )
        self.assertEqual(clean.returncode, 0, clean.stderr)
        self.assertIn("No static findings", clean.stdout)

    def test_cli_missing_directory_exits_2(self) -> None:
        script = ROOT / "scripts" / "analyze.py"
        proc = subprocess.run(
            [sys.executable, str(script), str(ROOT / "does-not-exist")],
            capture_output=True, text=True, encoding="utf-8", check=False,
        )
        self.assertEqual(proc.returncode, 2)
        self.assertIn("not found", proc.stderr.lower())


if __name__ == "__main__":
    unittest.main()

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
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
    "missing-permission": {"SEC001"},
    "unsafe-input": {"SEC011"},
    "nms-access": {"FOLIA008"},
    "hot-event": {"FOLIA009"},
    "hardcoded-secret": {"SEC021"},
    "sql-injection": {"SEC009"},
    "ssrf": {"SEC015"},
    "auth-bypass": {"SEC004"},
    "gui-title-compare": {"GUI001"},
    "gui-no-cancel": {"GUI002", "GUI003"},
    "gui-dupe-race": {"GUI012"},
    "color-legacy-chatcolor": {"COLOR001"},
    "color-minimessage-injection": {"COLOR005", "COLOR007", "SEC016"},
    "static-player-reference": {"PERF001"},
    "blocking-chunk-load": {"PERF002"},
    "missing-ondisable-cleanup": {"STAB001"},
    "missing-ignorecancelled": {"PERF005"},
    "monitor-mutation": {"PERF006"},
    "setop-true": {"SEC004"},
    "path-traversal": {"SEC013"},
    "zip-slip": {"SEC014"},
    "unsafe-deserialization": {"SEC008"},
    "runtime-exec": {"SEC006"},
    "missing-config-validation": {"STAB003"},
    "missing-db-close": {"SEC010"},
    "missing-rate-limit": {"SEC020"},
    "dos-book-sign-packet": {"SEC019"},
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
        self.assertEqual(report["rule_counts"], {"SEC001": 2})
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

    def test_cli_category_is_case_insensitive(self) -> None:
        script = ROOT / "scripts" / "analyze.py"
        for value in ("FOLIA", "folia", "Folia"):
            with self.subTest(value=value):
                proc = subprocess.run(
                    [sys.executable, str(script), str(BAD / "legacy-scheduler"),
                     "--category", value, "--format", "json"],
                    capture_output=True, text=True, encoding="utf-8", check=False,
                )
                self.assertEqual(proc.returncode, 1, proc.stderr)
                self.assertEqual(json.loads(proc.stdout)["rule_counts"], {"FOLIA002": 1})

    def test_source_files_skips_build_dirs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = root / "src"
            src.mkdir()
            (src / "Main.java").write_text("class Main {}", encoding="utf-8")
            for skipped in (".git", "target", "build", "out", ".gradle", ".idea"):
                folder = root / skipped
                folder.mkdir()
                (folder / "Ignored.java").write_text("class Ignored {}", encoding="utf-8")
            found = {path.relative_to(root).as_posix() for path in analyze._source_files(root)}
            self.assertEqual(found, {"src/Main.java"})


class SuggestedFixTests(unittest.TestCase):
    """Offline checks for the gated regex rewrite path."""

    def _copy_fixture(self, tmp: str) -> Path:
        target = Path(tmp) / "sync-teleport"
        shutil.copytree(BAD / "sync-teleport", target)
        return target

    def _snapshot(self, root: Path) -> dict[str, str]:
        return {
            path.relative_to(root).as_posix(): path.read_text(encoding="utf-8")
            for path in root.rglob("*") if path.is_file()
        }

    def test_fix_prints_diff_and_leaves_tree_untouched(self) -> None:
        script = ROOT / "scripts" / "analyze.py"
        with tempfile.TemporaryDirectory() as tmp:
            target = self._copy_fixture(tmp)
            before = self._snapshot(target)
            proc = subprocess.run(
                [sys.executable, str(script), str(target), "--fix"],
                capture_output=True, text=True, encoding="utf-8", check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIn(
                "SUGGESTED REGEX REWRITE — review before applying; "
                "return types and control flow can change.",
                proc.stdout,
            )
            self.assertIn("teleportAsync", proc.stdout)
            self.assertEqual(self._snapshot(target), before)

    def test_apply_without_unsafe_regex_refuses_and_leaves_tree_untouched(self) -> None:
        script = ROOT / "scripts" / "analyze.py"
        with tempfile.TemporaryDirectory() as tmp:
            target = self._copy_fixture(tmp)
            before = self._snapshot(target)
            proc = subprocess.run(
                [sys.executable, str(script), str(target), "--fix", "--apply"],
                capture_output=True, text=True, encoding="utf-8", check=False,
            )
            self.assertEqual(proc.returncode, 2)
            self.assertIn("--unsafe-regex", proc.stderr)
            self.assertEqual(self._snapshot(target), before)

    def test_apply_with_unsafe_regex_prints_files_and_writes(self) -> None:
        script = ROOT / "scripts" / "analyze.py"
        with tempfile.TemporaryDirectory() as tmp:
            target = self._copy_fixture(tmp)
            before = self._snapshot(target)
            proc = subprocess.run(
                [sys.executable, str(script), str(target), "--fix", "--apply", "--unsafe-regex"],
                capture_output=True, text=True, encoding="utf-8", check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIn("modifying: ", proc.stdout)
            self.assertIn("teleportAsync", proc.stdout)
            after = self._snapshot(target)
            self.assertNotEqual(after, before)
            changed = [name for name in after if after[name] != before.get(name)]
            self.assertTrue(changed)
            self.assertIn("teleportAsync", "\n".join(after[name] for name in changed))

    def test_json_has_suggested_fix_and_legacy_alias(self) -> None:
        target = (BAD / "sync-teleport").resolve()
        report = analyze.summarize(analyze.scan_plugin(target), target)
        items = [item for item in report["findings"] if item["rule"] == "FOLIA003"]
        self.assertTrue(items)
        for item in items:
            self.assertIn("suggested_fix", item)
            self.assertEqual(item["safe_fix"], item["suggested_fix"])


if __name__ == "__main__":
    unittest.main()

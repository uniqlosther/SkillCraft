"""Tests for skill frontmatter validation and installation."""
from __future__ import annotations

import contextlib
import io
import tempfile
import unittest
from pathlib import Path

import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import install_skill  # noqa: E402
import validate_skill  # noqa: E402

VALID = """---
name: demo-skill
description: Demo skill. Use when testing the validator.
---

# demo-skill

Body.
"""


def write_skill(base: Path, name: str, text: str) -> Path:
    skill_dir = base / name
    skill_dir.mkdir(parents=True)
    (skill_dir / "SKILL.md").write_text(text, encoding="utf-8")
    return skill_dir


class ValidatorTests(unittest.TestCase):
    def test_repository_skill_is_valid(self) -> None:
        self.assertEqual(validate_skill.validate(ROOT / "skills" / "folia-migrator"), [])

    def test_root_skill_is_valid_with_flag(self) -> None:
        self.assertEqual(validate_skill.validate(ROOT / "SKILL.md", root_skill=True), [])

    def test_root_skill_without_flag_reports_name_mismatch(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            skill = write_skill(
                Path(tmp),
                "not-the-skill-name",
                (ROOT / "SKILL.md").read_text(encoding="utf-8"),
            )
            errors = validate_skill.validate(skill / "SKILL.md")
        self.assertTrue(any("parent directory" in error for error in errors))

    def test_valid_minimal_skill(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            skill = write_skill(Path(tmp), "demo-skill", VALID)
            self.assertEqual(validate_skill.validate(skill), [])

    def test_missing_frontmatter(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            skill = write_skill(Path(tmp), "demo-skill", "# no frontmatter\n")
            errors = validate_skill.validate(skill)
            self.assertTrue(any("line 1" in error for error in errors))

    def test_unclosed_frontmatter(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            skill = write_skill(Path(tmp), "demo-skill", "---\nname: demo-skill\n")
            errors = validate_skill.validate(skill)
            self.assertTrue(any("closing" in error for error in errors))

    def test_name_must_match_parent(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            skill = write_skill(Path(tmp), "other-dir", VALID)
            errors = validate_skill.validate(skill)
            self.assertTrue(any("does not match parent" in error for error in errors))

    def test_invalid_name_shapes(self) -> None:
        for bad in ("Demo-Skill", "-demo", "demo-", "demo--skill", "demo_skill"):
            with self.subTest(bad=bad), tempfile.TemporaryDirectory() as tmp:
                text = VALID.replace("demo-skill", bad)
                skill = write_skill(Path(tmp), "demo-skill", text)
                errors = validate_skill.validate(skill)
                self.assertTrue(any("must match" in error for error in errors), errors)

    def test_name_length_bounds(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            text = VALID.replace("demo-skill", "abc")
            skill = write_skill(Path(tmp), "abc", text)
            errors = validate_skill.validate(skill)
            self.assertTrue(any("4-64" in error for error in errors))
        with tempfile.TemporaryDirectory() as tmp:
            long_name = "a" * 65
            text = VALID.replace("demo-skill", long_name)
            skill = write_skill(Path(tmp), long_name, text)
            errors = validate_skill.validate(skill)
            self.assertTrue(any("4-64" in error for error in errors))

    def test_description_requires_marker_and_bound(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            text = VALID.replace("Use when testing the validator.", "Testing only.")
            skill = write_skill(Path(tmp), "demo-skill", text)
            errors = validate_skill.validate(skill)
            self.assertTrue(any("Use when" in error for error in errors))
        with tempfile.TemporaryDirectory() as tmp:
            text = VALID.replace("Use when testing the validator.", "Use when " + "x" * 1100)
            skill = write_skill(Path(tmp), "demo-skill", text)
            errors = validate_skill.validate(skill)
            self.assertTrue(any("1024" in error for error in errors))

    def test_body_line_limit(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            body = "\n".join(f"line {index}" for index in range(501))
            skill = write_skill(Path(tmp), "demo-skill", VALID + body)
            errors = validate_skill.validate(skill)
            self.assertTrue(any("500" in error for error in errors))

    def test_empty_references_directory(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            skill = write_skill(Path(tmp), "demo-skill", VALID)
            (skill / "references").mkdir()
            errors = validate_skill.validate(skill)
            self.assertTrue(any("references/" in error for error in errors))

    def test_cli_exit_codes(self) -> None:
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            self.assertEqual(validate_skill.main([str(ROOT / "skills" / "folia-migrator")]), 0)
        self.assertIn("OK", out.getvalue())
        with tempfile.TemporaryDirectory() as tmp:
            skill = write_skill(Path(tmp), "demo-skill", "# no frontmatter\n")
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                self.assertEqual(validate_skill.main([str(skill)]), 1)
            self.assertIn("FAIL", err.getvalue())


class InstallerTests(unittest.TestCase):
    def make_repo(self, base: Path) -> Path:
        repo = base / "repo"
        skill = repo / "skills" / "folia-migrator"
        skill.mkdir(parents=True)
        (skill / "SKILL.md").write_text(VALID, encoding="utf-8")
        (repo / "scripts").mkdir()
        (repo / "scripts" / "tool.py").write_text("print('x')\n", encoding="utf-8")
        (repo / "references").mkdir()
        (repo / "references" / "note.md").write_text("# note\n", encoding="utf-8")
        return repo

    def test_project_destinations(self) -> None:
        repo = Path("/work/repo")
        self.assertEqual(
            install_skill.destinations("claude-code", "project", repo),
            [repo / ".claude" / "skills" / "folia-migrator"],
        )
        self.assertEqual(
            install_skill.destinations("opencode", "project", repo),
            [repo / ".opencode" / "skills" / "folia-migrator"],
        )
        self.assertEqual(len(install_skill.destinations("all", "project", repo)), 2)

    def test_global_destinations(self) -> None:
        home = Path.home()
        self.assertEqual(
            install_skill.destinations("claude-code", "global", Path("/work/repo")),
            [home / ".claude" / "skills" / "folia-migrator"],
        )
        self.assertEqual(
            install_skill.destinations("opencode", "global", Path("/work/repo")),
            [home / ".config" / "opencode" / "skills" / "folia-migrator"],
        )

    def test_dry_run_writes_nothing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = self.make_repo(Path(tmp))
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = install_skill.main(
                    ["--target", "all", "--scope", "project", "--repo-root", str(repo), "--dry-run"]
                )
            self.assertEqual(code, 0)
            self.assertFalse((repo / ".claude").exists())
            self.assertFalse((repo / ".opencode").exists())
            self.assertEqual(out.getvalue().count("would install"), 2)

    def test_install_copies_skill_scripts_and_references(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = self.make_repo(Path(tmp))
            with contextlib.redirect_stdout(io.StringIO()):
                code = install_skill.main(["--target", "claude-code", "--repo-root", str(repo)])
            self.assertEqual(code, 0)
            dest = repo / ".claude" / "skills" / "folia-migrator"
            self.assertTrue((dest / "SKILL.md").is_file())
            self.assertTrue((dest / "scripts" / "tool.py").is_file())
            self.assertTrue((dest / "references" / "note.md").is_file())
            self.assertFalse((repo / ".opencode").exists())

    def test_missing_source_returns_2(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "empty"
            repo.mkdir()
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                code = install_skill.main(["--repo-root", str(repo)])
            self.assertEqual(code, 2)
            self.assertIn("not found", err.getvalue())


if __name__ == "__main__":
    unittest.main()

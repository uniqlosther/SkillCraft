from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import rewrite_links  # noqa: E402


class RewriteTextTests(unittest.TestCase):
    def test_github_raw_api_and_shields_links(self) -> None:
        text = (
            "Repo https://github.com/ProjectUnified/MineLib and "
            "https://raw.githubusercontent.com/ProjectUnified/MineLib/main/README.md plus "
            "https://api.github.com/repos/ProjectUnified/MineLib/issues and "
            "https://img.shields.io/github/license/ProjectUnified/MineLib\n"
        )
        updated = rewrite_links.rewrite_text(text, "ProjectUnified/MineLib", "uniqlovedb4/MineLib")
        self.assertIn("github.com/uniqlovedb4/MineLib", updated)
        self.assertIn("raw.githubusercontent.com/uniqlovedb4/MineLib/main/README.md", updated)
        self.assertIn("api.github.com/repos/uniqlovedb4/MineLib/issues", updated)
        self.assertIn("img.shields.io/github/license/uniqlovedb4/MineLib", updated)
        self.assertNotIn("ProjectUnified/MineLib", updated)

    def test_leaves_other_repos_and_crlf_line_endings_alone(self) -> None:
        text = "Keep https://github.com/Other/Repo and https://github.com/ProjectUnified/MineLib-extra\r\n"
        updated = rewrite_links.rewrite_text(text, "ProjectUnified/MineLib", "uniqlovedb4/MineLib")
        self.assertEqual(updated, text)

    def test_descriptor_rewrites_website_only(self) -> None:
        text = (
            "name: Demo\n"
            "website: https://github.com/ProjectUnified/MineLib # old site\n"
            "description: links https://github.com/ProjectUnified/MineLib stay untouched here\n"
        )
        updated = rewrite_links.rewrite_text(
            text, "ProjectUnified/MineLib", "uniqlovedb4/MineLib", descriptor=True
        )
        self.assertIn("website: https://github.com/uniqlovedb4/MineLib # old site\n", updated)
        self.assertIn("description: links https://github.com/ProjectUnified/MineLib stay untouched here\n", updated)

    def test_same_repo_is_noop(self) -> None:
        text = "https://github.com/ProjectUnified/MineLib\n"
        self.assertEqual(
            rewrite_links.rewrite_text(text, "ProjectUnified/MineLib", "ProjectUnified/MineLib"), text
        )

    def test_invalid_repo_rejected(self) -> None:
        for bad in ("not-a-repo", "a/b/c", "../x", "owner/..", "owner/repo name"):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    rewrite_links.rewrite_text("x", bad, "uniqlovedb4/MineLib")


class RepoRewriteTests(unittest.TestCase):
    def _make_repo(self, base: Path) -> Path:
        (base / "src").mkdir(parents=True)
        (base / "README.md").write_text(
            "See https://github.com/ProjectUnified/MineLib.\n", encoding="utf-8"
        )
        (base / "plugin.yml").write_text(
            "name: Demo\nwebsite: https://github.com/ProjectUnified/MineLib\nscripts: latest\n",
            encoding="utf-8",
        )
        (base / "CREDITS.md").write_text(
            "Upstream https://github.com/ProjectUnified/MineLib\n", encoding="utf-8"
        )
        (base / "build").mkdir()
        (base / "build" / "README.md").write_text(
            "Generated https://github.com/ProjectUnified/MineLib\n", encoding="utf-8"
        )
        return base

    def test_plan_skips_build_and_credits(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = self._make_repo(Path(tmp))
            planned = rewrite_links.plan_rewrite(base, "ProjectUnified/MineLib", "uniqlovedb4/MineLib")
            rels = [p.relative_to(base).as_posix() for p, _, _ in planned]
            self.assertEqual(rels, ["README.md", "plugin.yml"])
            self.assertIn("Upstream https://github.com/ProjectUnified/MineLib", (base / "CREDITS.md").read_text(encoding="utf-8"))
            self.assertIn("Generated https://github.com/ProjectUnified/MineLib", (base / "build" / "README.md").read_text(encoding="utf-8"))

    def test_cli_dry_run_prints_diff_and_apply_writes(self) -> None:
        script = ROOT / "scripts" / "rewrite_links.py"
        with tempfile.TemporaryDirectory() as tmp:
            base = self._make_repo(Path(tmp))
            dry = subprocess.run(
                [sys.executable, str(script), str(base),
                 "--upstream", "ProjectUnified/MineLib", "--target", "uniqlovedb4/MineLib"],
                capture_output=True, text=True, encoding="utf-8", check=False,
            )
            self.assertEqual(dry.returncode, 0, dry.stderr)
            self.assertIn("diff --git", dry.stdout)
            self.assertIn("-See https://github.com/ProjectUnified/MineLib.", dry.stdout)
            self.assertIn("+See https://github.com/uniqlovedb4/MineLib.", dry.stdout)
            self.assertIn("ProjectUnified/MineLib", (base / "README.md").read_text(encoding="utf-8"))

            applied = subprocess.run(
                [sys.executable, str(script), str(base), "--apply",
                 "--upstream", "ProjectUnified/MineLib", "--target", "uniqlovedb4/MineLib"],
                capture_output=True, text=True, encoding="utf-8", check=False,
            )
            self.assertEqual(applied.returncode, 0, applied.stderr)
            self.assertIn("Rewrote links in 2 file(s).", applied.stdout)
            self.assertIn("uniqlovedb4/MineLib", (base / "README.md").read_text(encoding="utf-8"))
            self.assertIn("website: https://github.com/uniqlovedb4/MineLib", (base / "plugin.yml").read_text(encoding="utf-8"))

            again = subprocess.run(
                [sys.executable, str(script), str(base),
                 "--upstream", "ProjectUnified/MineLib", "--target", "uniqlovedb4/MineLib"],
                capture_output=True, text=True, encoding="utf-8", check=False,
            )
            self.assertEqual(again.returncode, 0, again.stderr)
            self.assertIn("nothing to rewrite", again.stdout)

    def test_cli_invalid_repo_exits_2(self) -> None:
        script = ROOT / "scripts" / "rewrite_links.py"
        with tempfile.TemporaryDirectory() as tmp:
            proc = subprocess.run(
                [sys.executable, str(script), tmp, "--upstream", "bad", "--target", "uniqlovedb4/x"],
                capture_output=True, text=True, encoding="utf-8", check=False,
            )
            self.assertEqual(proc.returncode, 2)
            self.assertIn("OWNER/REPO", proc.stderr)


if __name__ == "__main__":
    unittest.main()

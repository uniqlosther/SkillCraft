from __future__ import annotations

import contextlib
import io
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import fork  # noqa: E402


def make_result(args: list[str], returncode: int = 0, stdout: str = "", stderr: str = "") -> subprocess.CompletedProcess[str]:
    return subprocess.CompletedProcess(args, returncode, stdout, stderr)


class FakeRunner:
    def __init__(self, responses: dict[tuple[str, ...], tuple[int, str, str]] | None = None) -> None:
        self.responses = responses or {}
        self.calls: list[tuple[list[str], Path | None]] = []

    def __call__(self, args, cwd=None):
        args = list(args)
        self.calls.append((args, cwd))
        if tuple(args) in self.responses:
            code, out, err = self.responses[tuple(args)]
            return make_result(args, code, out, err)
        if args[:2] == ["git", "remote"] and len(args) == 2:
            return make_result(args, 0, "\n".join(self.remotes) + ("\n" if self.remotes else ""))
        return make_result(args, 0, "")

    remotes: list[str] = []


class ValidationTests(unittest.TestCase):
    def test_validate_repo(self) -> None:
        self.assertEqual(fork.validate_repo("owner/repo", "upstream"), "owner/repo")
        for bad in ("repo", "a/b/c", "owner/", "/repo", "owner/repo name"):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    fork.validate_repo(bad, "upstream")

    def test_validate_name(self) -> None:
        self.assertEqual(fork.validate_name("my-fork_1"), "my-fork_1")
        for bad in ("", ".", "..", "a/b", "a b"):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    fork.validate_name(bad)


class AuthAndStateTests(unittest.TestCase):
    def test_check_auth_uses_gh_auth_status(self) -> None:
        runner = FakeRunner({("gh", "auth", "status"): (0, "logged in", "")})
        self.assertTrue(fork.check_auth(run=runner))
        self.assertEqual(runner.calls[0][0], ["gh", "auth", "status"])

        runner = FakeRunner({("gh", "auth", "status"): (1, "", "not logged in")})
        self.assertFalse(fork.check_auth(run=runner))

    def test_git_is_clean(self) -> None:
        clean = FakeRunner({("git", "status", "--porcelain"): (0, "", "")})
        dirty = FakeRunner({("git", "status", "--porcelain"): (0, " M README.md\n", "")})
        failed = FakeRunner({("git", "status", "--porcelain"): (128, "", "not a repo")})
        with tempfile.TemporaryDirectory() as tmp:
            self.assertTrue(fork.git_is_clean(Path(tmp), run=clean))
            self.assertFalse(fork.git_is_clean(Path(tmp), run=dirty))
            self.assertFalse(fork.git_is_clean(Path(tmp), run=failed))


class ForkSetupTests(unittest.TestCase):
    def test_ensure_fork_creates_named_fork(self) -> None:
        responses = {
            ("gh", "api", "user", "--jq", ".login"): (0, "uniqlovedb4\n", ""),
            ("gh", "repo", "view", "uniqlovedb4/my-fork", "--json", "parent", "--jq", ".parent.nameWithOwner // \"\""): (1, "", "not found"),
            ("gh", "repo", "fork", "ProjectUnified/MineLib", "--clone=false", "--remote=false", "--fork-name", "my-fork"): (0, "", ""),
        }
        runner = FakeRunner(responses)
        target, owner = fork.ensure_fork("ProjectUnified/MineLib", "my-fork", run=runner)
        self.assertEqual((target, owner), ("uniqlovedb4/my-fork", "uniqlovedb4"))
        self.assertIn(
            (["gh", "repo", "fork", "ProjectUnified/MineLib", "--clone=false", "--remote=false", "--fork-name", "my-fork"], None),
            runner.calls,
        )

    def test_ensure_fork_reuses_existing_fork_of_same_upstream(self) -> None:
        responses = {
            ("gh", "api", "user", "--jq", ".login"): (0, "uniqlovedb4\n", ""),
            ("gh", "repo", "view", "uniqlovedb4/MineLib", "--json", "parent", "--jq", ".parent.nameWithOwner // \"\""): (0, "ProjectUnified/MineLib\n", ""),
        }
        runner = FakeRunner(responses)
        self.assertEqual(fork.ensure_fork("ProjectUnified/MineLib", None, run=runner), ("uniqlovedb4/MineLib", "uniqlovedb4"))
        self.assertNotIn("fork", [call[0][2] for call in runner.calls if call[0][:2] == ["gh", "repo"]])

    def test_ensure_fork_rejects_unrelated_repo(self) -> None:
        responses = {
            ("gh", "api", "user", "--jq", ".login"): (0, "uniqlovedb4\n", ""),
            ("gh", "repo", "view", "uniqlovedb4/MineLib", "--json", "parent", "--jq", ".parent.nameWithOwner // \"\""): (0, "Someone/Else\n", ""),
        }
        with self.assertRaises(RuntimeError):
            fork.ensure_fork("ProjectUnified/MineLib", None, run=FakeRunner(responses))

    def test_configure_remotes_keeps_upstream_and_origin(self) -> None:
        class RemoteRunner(FakeRunner):
            remotes = ["origin"]

            def __call__(self, args, cwd=None):
                args = list(args)
                self.calls.append((args, cwd))
                if args == ["git", "remote"]:
                    return make_result(args, 0, "\n".join(self.remotes) + "\n")
                if args[:3] == ["git", "remote", "rename"]:
                    self.remotes = ["upstream"]
                    return make_result(args)
                if args[:3] == ["git", "remote", "add"]:
                    self.remotes.append(args[3])
                    return make_result(args)
                return make_result(args)

        runner = RemoteRunner()
        with tempfile.TemporaryDirectory() as tmp:
            fork.configure_remotes(Path(tmp), "ProjectUnified/MineLib", "uniqlovedb4/MineLib", run=runner)
        commands = [call[0] for call in runner.calls]
        self.assertIn(["git", "remote", "rename", "origin", "upstream"], commands)
        self.assertIn(["git", "remote", "set-url", "upstream", "https://github.com/ProjectUnified/MineLib.git"], commands)
        self.assertIn(["git", "remote", "add", "origin", "https://github.com/uniqlovedb4/MineLib.git"], commands)
        self.assertIn(["git", "fetch", "upstream"], commands)
        self.assertIn(["gh", "repo", "set-default", "uniqlovedb4/MineLib"], commands)

    def test_push_is_never_forced(self) -> None:
        runner = FakeRunner()
        with tempfile.TemporaryDirectory() as tmp:
            fork.push_to_fork(Path(tmp), "main", run=runner)
        self.assertEqual(runner.calls[0][0], ["git", "push", "-u", "origin", "main"])
        self.assertNotIn("--force", runner.calls[0][0])


class GeneratedFilesTests(unittest.TestCase):
    def test_gitfile_config_and_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            (base / "src").mkdir()
            config = fork.build_gitfile_config(base, "ProjectUnified/MineLib")
            self.assertEqual(config["upstream"], "https://github.com/ProjectUnified/MineLib.git")
            self.assertEqual(config["refFile"], "upstream.ref")
            self.assertEqual(config["patches"], "patches")
            self.assertIn(["src", "src"], config["sources"])

            fork.write_fork_files(base, "ProjectUnified/MineLib", "uniqlovedb4/MineLib", "abc123", "MIT", ["alice", "bob"])
            self.assertTrue((base / "gitfile.json").is_file())
            self.assertEqual((base / "upstream.ref").read_text(encoding="utf-8"), "abc123\n")
            self.assertTrue((base / "patches").is_dir())
            self.assertIn(".gitfile/", (base / ".gitignore").read_text(encoding="utf-8").splitlines())
            workflow = (base / ".github" / "workflows" / "update-upstream.yml").read_text(encoding="utf-8")
            self.assertIn(
                "ProjectUnified/GitFile/.github/workflows/update-upstream.yml@c41c7726ceada3dba2f9165aba6efe1211d7cd63",
                workflow,
            )
            self.assertIn("UPDATE_TOKEN", workflow)
            credits = (base / "CREDITS.md").read_text(encoding="utf-8")
            self.assertIn("ProjectUnified/MineLib", credits)
            self.assertIn("alice", credits)
            self.assertIn("bob", credits)
            self.assertIn("`MIT`", credits)

    def test_gitfile_config_requires_sources(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(RuntimeError):
                fork.build_gitfile_config(Path(tmp), "ProjectUnified/MineLib")

    def test_credits_fallback_without_authors(self) -> None:
        text = fork.credits_text("a/b", "c/d", "NOASSERTION", [])
        self.assertIn("See upstream repository history", text)
        self.assertNotIn("same upstream license", text)
        self.assertIn("could not be determined", text)

    def test_write_fork_files_warns_on_unknown_license(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            (base / "src").mkdir()
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                fork.write_fork_files(base, "ProjectUnified/MineLib", "me/MineLib", "abc123", "NOASSERTION", [])
            self.assertIn("warning", err.getvalue())
            credits = (base / "CREDITS.md").read_text(encoding="utf-8")
            self.assertNotIn("same upstream license", credits)

    def test_write_fork_files_known_license_has_no_warning(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            (base / "src").mkdir()
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                fork.write_fork_files(base, "ProjectUnified/MineLib", "me/MineLib", "abc123", "MIT", ["alice"])
            self.assertEqual(err.getvalue(), "")
            credits = (base / "CREDITS.md").read_text(encoding="utf-8")
            self.assertIn("same upstream license", credits)

    def test_workflow_documents_github_token_caveat(self) -> None:
        text = fork.workflow_text()
        self.assertIn("GITHUB_TOKEN", text)
        self.assertIn("do not trigger", text)

    def test_gitfile_config_has_no_pasta_lane_by_default(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            (base / "src").mkdir()
            config = fork.build_gitfile_config(base, "ProjectUnified/MineLib")
            self.assertNotIn("pasta", config)

    def test_pasta_lane_in_gitfile_config(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            (base / "src").mkdir()
            config = fork.build_gitfile_config(base, "ProjectUnified/MineLib", "develop")
            self.assertEqual(
                config["pasta"],
                {
                    "upstream": "https://github.com/Summer110622/pasta.git",
                    "ref": "develop",
                    "refFile": "pasta.ref",
                },
            )

    def test_write_fork_files_records_pasta_ref_gitignore_and_credit(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            (base / "src").mkdir()
            fork.write_fork_files(base, "ProjectUnified/MineLib", "me/MineLib", "abc123", "MIT", ["alice"], "develop")
            self.assertEqual((base / "pasta.ref").read_text(encoding="utf-8"), "develop\n")
            self.assertIn("pasta-cli.jar", (base / ".gitignore").read_text(encoding="utf-8").splitlines())
            credits = (base / "CREDITS.md").read_text(encoding="utf-8")
            self.assertIn("Summer110622/pasta", credits)
            self.assertIn("Copyright (c) 2026 MARVserver", credits)
            self.assertIn("MIT", credits)


class MainFlowTests(unittest.TestCase):
    def _git_dir(self, base: Path) -> Path:
        (base / ".git").mkdir()
        return base

    def test_unauthenticated_prints_one_line_and_stops(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = self._git_dir(Path(tmp))
            out = io.StringIO()
            with mock.patch.object(fork, "check_auth", return_value=False):
                with contextlib.redirect_stdout(out):
                    code = fork.main(["--repo-dir", str(base), "--upstream", "ProjectUnified/MineLib", "--yes"])
            self.assertEqual(code, 2)
            self.assertEqual(out.getvalue().strip(), fork.UNAUTHENTICATED_LINE)
            self.assertEqual(len(out.getvalue().strip().splitlines()), 1)

    def test_requires_yes_before_any_github_action(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = self._git_dir(Path(tmp))
            out = io.StringIO()
            with mock.patch.object(fork, "check_auth", return_value=True), \
                 mock.patch.object(fork, "ensure_fork") as ensure:
                with contextlib.redirect_stdout(out):
                    code = fork.main(["--repo-dir", str(base), "--upstream", "ProjectUnified/MineLib"])
            self.assertEqual(code, 2)
            ensure.assert_not_called()
            self.assertIn("--yes", out.getvalue())

    def test_dirty_tree_refused(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = self._git_dir(Path(tmp))
            err = io.StringIO()
            with mock.patch.object(fork, "check_auth", return_value=True), \
                 mock.patch.object(fork, "git_is_clean", return_value=False):
                with contextlib.redirect_stderr(err):
                    code = fork.main(["--repo-dir", str(base), "--upstream", "ProjectUnified/MineLib", "--yes"])
            self.assertEqual(code, 2)
            self.assertIn("not clean", err.getvalue())

    def test_invalid_inputs_exit_2(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                code = fork.main(["--repo-dir", tmp, "--upstream", "bad", "--yes"])
            self.assertEqual(code, 2)
            self.assertIn("OWNER/REPO", err.getvalue())

    def test_invalid_pasta_ref_exits_2(self) -> None:
        for bad in ("bad ref", "../evil", "-flag"):
            with self.subTest(bad=bad), tempfile.TemporaryDirectory() as tmp:
                err = io.StringIO()
                with contextlib.redirect_stderr(err):
                    code = fork.main(
                        ["--repo-dir", tmp, "--upstream", "ProjectUnified/MineLib", "--yes", f"--pasta-ref={bad}"]
                    )
                self.assertEqual(code, 2)
                self.assertIn("Invalid --pasta-ref", err.getvalue())

    def _run_main_capturing_pasta_ref(self, extra: list[str]) -> str | None:
        captured: dict[str, str | None] = {}

        def fake_write(root, upstream, target, ref, license_spdx, authors, pasta_ref=None):
            captured["pasta_ref"] = pasta_ref

        with tempfile.TemporaryDirectory() as tmp:
            base = self._git_dir(Path(tmp))
            with mock.patch.object(fork, "check_auth", return_value=True), \
                 mock.patch.object(fork, "git_is_clean", return_value=True), \
                 mock.patch.object(fork, "ensure_fork", return_value=("me/MineLib", "me")), \
                 mock.patch.object(fork, "configure_remotes"), \
                 mock.patch.object(fork, "upstream_metadata", return_value=("MIT", ["alice"])), \
                 mock.patch.object(fork, "resolve_upstream_ref", return_value="abc123"), \
                 mock.patch.object(fork, "plan_rewrite", return_value=[]), \
                 mock.patch.object(fork, "unified_diffs", return_value=""), \
                 mock.patch.object(fork, "write_fork_files", side_effect=fake_write), \
                 mock.patch.object(fork, "_must"), \
                 mock.patch.object(fork, "push_to_fork"):
                code = fork.main(["--repo-dir", str(base), "--upstream", "ProjectUnified/MineLib", "--yes", *extra])
        self.assertEqual(code, 0)
        return captured["pasta_ref"]

    def test_pasta_flag_uses_default_develop_ref(self) -> None:
        self.assertEqual(self._run_main_capturing_pasta_ref(["--pasta"]), "develop")

    def test_pasta_ref_implies_pasta_lane(self) -> None:
        self.assertEqual(self._run_main_capturing_pasta_ref(["--pasta-ref", "v2.0.0"]), "v2.0.0")

    def test_no_pasta_flag_keeps_lane_off(self) -> None:
        self.assertIsNone(self._run_main_capturing_pasta_ref([]))


if __name__ == "__main__":
    unittest.main()

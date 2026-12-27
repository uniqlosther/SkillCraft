from __future__ import annotations

import contextlib
import hashlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import pasta  # noqa: E402


def completed(returncode: int, stdout: str = "", stderr: str = "") -> subprocess.CompletedProcess[str]:
    return subprocess.CompletedProcess(args=[], returncode=returncode, stdout=stdout, stderr=stderr)


class PastaRunnerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.plugin = self.root / "plugin.jar"
        self.plugin.write_bytes(b"PK\x03\x04fake")
        self.pasta_jar = self.root / "pasta-cli.jar"
        self.pasta_jar.write_bytes(b"PK\x03\x04fake")
        self.output = self.root / "patched"

    def invoke(self, argv: list[str], runner) -> tuple[int, dict, str]:
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.object(pasta, "RUNNER", runner), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = pasta.main(argv)
        return code, json.loads(out.getvalue()), err.getvalue()

    def test_happy_path_invokes_external_cli_and_reports(self) -> None:
        calls: list[list[str]] = []

        def runner(command: list[str]) -> subprocess.CompletedProcess[str]:
            calls.append(command)
            Path(self.output).mkdir(parents=True, exist_ok=True)
            (Path(self.output) / "plugin.jar").write_bytes(b"PK\x03\x04patched")
            return completed(0)

        code, report, _ = self.invoke(
            ["--jar", str(self.plugin), "--pasta-jar", str(self.pasta_jar), "--output", str(self.output)],
            runner,
        )
        self.assertEqual(code, 0)
        self.assertEqual(len(calls), 1)
        self.assertEqual(
            calls[0],
            ["java", "-jar", str(self.pasta_jar), "--output", str(self.output), str(self.plugin)],
        )
        self.assertEqual(report["status"], "patched")
        self.assertEqual(report["input"], str(self.plugin))
        self.assertEqual(report["output_dir"], str(self.output))
        self.assertEqual(report["patched_files"], ["plugin.jar"])
        self.assertEqual(report["pasta_jar"], str(self.pasta_jar))
        self.assertIn("staging server", report["runtime_safety_warning"])

    def test_command_is_a_list_so_no_shell_is_used(self) -> None:
        command = pasta.build_command("java", self.pasta_jar, self.output, self.plugin)
        self.assertIsInstance(command, list)
        self.assertTrue(all(isinstance(part, str) for part in command))
        with mock.patch("subprocess.run") as run:
            run.return_value = completed(0)
            pasta.run_command(command)
        run.assert_called_once()
        self.assertNotIn("shell", run.call_args.kwargs)

    def test_env_var_supplies_pasta_jar(self) -> None:
        def runner(command: list[str]) -> subprocess.CompletedProcess[str]:
            self.assertEqual(command[2], str(self.pasta_jar))
            Path(self.output).mkdir(parents=True, exist_ok=True)
            (Path(self.output) / "plugin.jar").write_bytes(b"PK\x03\x04patched")
            return completed(0)

        with mock.patch.dict(os.environ, {pasta.PASTA_ENV: str(self.pasta_jar)}):
            code, report, _ = self.invoke(["--jar", str(self.plugin), "--output", str(self.output)], runner)
        self.assertEqual(code, 0)
        self.assertEqual(report["pasta_jar"], str(self.pasta_jar))

    def test_missing_input_refuses_without_running(self) -> None:
        def runner(command: list[str]) -> subprocess.CompletedProcess[str]:
            raise AssertionError("runner must not be called")

        code, report, err = self.invoke(["--pasta-jar", str(self.pasta_jar)], runner)
        self.assertEqual(code, 2)
        self.assertEqual(report["status"], "failed")
        self.assertIn("missing --jar", report["error"])
        self.assertIn("missing --jar", err)

    def test_missing_pasta_cli_refuses_with_guidance(self) -> None:
        def runner(command: list[str]) -> subprocess.CompletedProcess[str]:
            raise AssertionError("runner must not be called")

        with mock.patch.dict(os.environ, {}, clear=True):
            code, report, err = self.invoke(["--jar", str(self.plugin)], runner)
        self.assertEqual(code, 2)
        self.assertIn(pasta.PASTA_ENV, report["error"])
        self.assertIn("--download", err)

    def test_pasta_failure_is_nonzero(self) -> None:
        def runner(command: list[str]) -> subprocess.CompletedProcess[str]:
            return completed(3, stderr="boom")

        code, report, err = self.invoke(
            ["--jar", str(self.plugin), "--pasta-jar", str(self.pasta_jar), "--output", str(self.output)],
            runner,
        )
        self.assertEqual(code, 1)
        self.assertEqual(report["status"], "failed")
        self.assertIn("code 3", report["error"])
        self.assertIn("boom", err)

    def test_empty_output_is_a_failure(self) -> None:
        def runner(command: list[str]) -> subprocess.CompletedProcess[str]:
            Path(self.output).mkdir(parents=True, exist_ok=True)
            return completed(0)

        code, report, _ = self.invoke(
            ["--jar", str(self.plugin), "--pasta-jar", str(self.pasta_jar), "--output", str(self.output)],
            runner,
        )
        self.assertEqual(code, 1)
        self.assertEqual(report["status"], "failed")
        self.assertEqual(report["patched_files"], [])

    def test_download_writes_bytes_without_shell(self) -> None:
        payload = b"PK\x03\x04downloaded"
        digest = hashlib.sha256(payload).hexdigest()
        target = self.root / "cache" / "pasta-cli.jar"
        url = "https://github.com/Summer110622/pasta/releases/download/v2.0.0/Folia-Phantom-CLI-2.0.0.jar"

        class FakeResponse(io.BytesIO):
            def __enter__(self) -> "FakeResponse":
                return self

            def __exit__(self, *exc_info: object) -> None:
                self.close()

        with mock.patch("urllib.request.urlopen", return_value=FakeResponse(payload)) as urlopen:
            written = pasta.download_pasta(url, target, digest)
        urlopen.assert_called_once()
        self.assertEqual(written, target)
        self.assertEqual(target.read_bytes(), payload)

    def test_download_requires_sha256_flag(self) -> None:
        def runner(command: list[str]) -> subprocess.CompletedProcess[str]:
            raise AssertionError("runner must not be called")

        with mock.patch("urllib.request.urlopen") as urlopen:
            code, report, err = self.invoke(
                [
                    "--jar",
                    str(self.plugin),
                    "--download",
                    "https://github.com/Summer110622/pasta/releases/download/v2.0.0/Folia-Phantom-CLI-2.0.0.jar",
                    "--output",
                    str(self.output),
                ],
                runner,
            )
        self.assertEqual(code, 2)
        self.assertEqual(report["status"], "failed")
        self.assertIn("--sha256", report["error"])
        self.assertIn("--sha256", err)
        urlopen.assert_not_called()

    def test_wrong_sha256_refuses_without_writing_target(self) -> None:
        payload = b"PK\x03\x04tampered"
        target = self.root / "cache" / "pasta-cli.jar"
        url = "https://github.com/Summer110622/pasta/releases/download/v2.0.0/Folia-Phantom-CLI-2.0.0.jar"

        class FakeResponse(io.BytesIO):
            def __enter__(self) -> "FakeResponse":
                return self

            def __exit__(self, *exc_info: object) -> None:
                self.close()

        with mock.patch("urllib.request.urlopen", return_value=FakeResponse(payload)):
            with self.assertRaisesRegex(ValueError, "sha256 mismatch"):
                pasta.download_pasta(url, target, "0" * 64)
        self.assertFalse(target.exists())
        self.assertEqual(list(target.parent.iterdir()), [])

    def test_non_https_url_is_refused(self) -> None:
        with self.assertRaisesRegex(ValueError, "HTTPS"):
            pasta.validate_download_url("http://github.com/a/b.jar")

    def test_disallowed_host_is_refused(self) -> None:
        for url in (
            "https://example.invalid/pasta.jar",
            "https://github.com.evil.example/pasta.jar",
            "https://evilgithubusercontent.com/pasta.jar",
        ):
            with self.assertRaisesRegex(ValueError, "github.com"):
                pasta.validate_download_url(url)

    def test_old_jar_is_not_reported_after_empty_run(self) -> None:
        self.output.mkdir(parents=True)
        (self.output / "old.jar").write_bytes(b"PK\x03\x04stale")

        def runner(command: list[str]) -> subprocess.CompletedProcess[str]:
            return completed(0)

        code, report, _ = self.invoke(
            ["--jar", str(self.plugin), "--pasta-jar", str(self.pasta_jar), "--output", str(self.output)],
            runner,
        )
        self.assertEqual(code, 1)
        self.assertEqual(report["status"], "failed")
        self.assertEqual(report["patched_files"], [])

    def test_only_new_or_changed_jars_are_reported(self) -> None:
        self.output.mkdir(parents=True)
        (self.output / "old.jar").write_bytes(b"PK\x03\x04stale")
        (self.output / "same.jar").write_bytes(b"PK\x03\x04same")

        def runner(command: list[str]) -> subprocess.CompletedProcess[str]:
            (self.output / "new.jar").write_bytes(b"PK\x03\x04new")
            (self.output / "same.jar").write_bytes(b"PK\x03\x04same")
            return completed(0)

        code, report, _ = self.invoke(
            ["--jar", str(self.plugin), "--pasta-jar", str(self.pasta_jar), "--output", str(self.output)],
            runner,
        )
        self.assertEqual(code, 0)
        self.assertEqual(report["patched_files"], ["new.jar"])

        def changing_runner(command: list[str]) -> subprocess.CompletedProcess[str]:
            (self.output / "old.jar").write_bytes(b"PK\x03\x04patched")
            return completed(0)

        code, report, _ = self.invoke(
            ["--jar", str(self.plugin), "--pasta-jar", str(self.pasta_jar), "--output", str(self.output)],
            changing_runner,
        )
        self.assertEqual(code, 0)
        self.assertEqual(report["patched_files"], ["old.jar"])


if __name__ == "__main__":
    unittest.main()

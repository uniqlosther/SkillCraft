#!/usr/bin/env python3
"""Patch a compiled Bukkit plugin JAR for Folia with the external pasta tool.

This is the optional bytecode lane. Source conversion is the default lane and
is strictly better when sources exist; this script is for plugins shipped only
as compiled JARs. pasta is a separate MIT project and is not vendored here.

Standard library only. No network access unless --download is passed.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Callable, Sequence

Runner = Callable[..., subprocess.CompletedProcess[str]]
DEFAULT_OUTPUT = Path("patched-plugins")
PASTA_ENV = "PASTA_CLI_JAR"
PASTA_ASSET = "Folia-Phantom-CLI-2.0.0.jar"
MAX_DOWNLOAD_BYTES = 100 * 1024 * 1024
ALLOWED_HOSTS = ("github.com",)
RUNTIME_WARNING = (
    "Bytecode transformation cannot guarantee that every Bukkit plugin is Folia-safe. "
    "Test patched plugins on a staging server before production use."
)
HASH_CHUNK = 1024 * 1024


def run_command(args: Sequence[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(list(args), capture_output=True, text=True, check=False)


RUNNER: Runner = run_command


def cache_path() -> Path:
    """Default download target. Kept outside the repo so JARs are never committed."""
    base = os.environ.get("XDG_CACHE_HOME")
    root = Path(base) if base else Path.home() / ".cache"
    return root / "skillcraft" / PASTA_ASSET


def resolve_pasta_jar(explicit: Path | None) -> Path | None:
    if explicit is not None:
        return explicit
    env = os.environ.get(PASTA_ENV)
    return Path(env) if env else None


def validate_download_url(url: str) -> None:
    parsed = urllib.parse.urlparse(url)
    host = (parsed.hostname or "").lower()
    if parsed.scheme != "https":
        raise ValueError("download URL must use HTTPS")
    if host not in ALLOWED_HOSTS and not host.endswith(".githubusercontent.com"):
        raise ValueError(
            "download URL host must be github.com or *.githubusercontent.com"
        )


def _file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(HASH_CHUNK), b""):
            digest.update(chunk)
    return digest.hexdigest()


def download_pasta(url: str, destination: Path, sha256: str) -> Path:
    """Download to a temp file, verify the SHA-256, then move into place."""
    validate_download_url(url)
    expected = sha256.strip().lower()
    if len(expected) != 64 or any(ch not in "0123456789abcdef" for ch in expected):
        raise ValueError("--sha256 must be a 64-character hex SHA-256 digest")
    destination.parent.mkdir(parents=True, exist_ok=True)
    tmp_name: str | None = None
    try:
        with urllib.request.urlopen(url, timeout=60) as response:
            headers = getattr(response, "headers", None)
            declared = headers.get("Content-Length") if headers else None
            if declared is not None and declared.isdigit() and int(declared) > MAX_DOWNLOAD_BYTES:
                raise ValueError(f"download exceeds {MAX_DOWNLOAD_BYTES} byte cap")
            with tempfile.NamedTemporaryFile(
                dir=destination.parent, prefix=".pasta-download-", delete=False
            ) as handle:
                tmp_name = handle.name
                digest = hashlib.sha256()
                total = 0
                while True:
                    chunk = response.read(HASH_CHUNK)
                    if not chunk:
                        break
                    total += len(chunk)
                    if total > MAX_DOWNLOAD_BYTES:
                        raise ValueError(f"download exceeds {MAX_DOWNLOAD_BYTES} byte cap")
                    digest.update(chunk)
                    handle.write(chunk)
        actual = digest.hexdigest()
        if actual != expected:
            raise ValueError(f"sha256 mismatch: expected {expected}, got {actual}")
        os.replace(tmp_name, destination)
        tmp_name = None
    finally:
        if tmp_name is not None:
            try:
                os.unlink(tmp_name)
            except OSError:
                pass
    return destination


def snapshot_jars(output: Path) -> dict[str, str]:
    if not output.is_dir():
        return {}
    return {
        path.name: _file_sha256(path)
        for path in output.iterdir()
        if path.is_file() and path.suffix.lower() == ".jar"
    }


def patched_jars(output: Path, before: dict[str, str] | None = None) -> list[str]:
    if not output.is_dir():
        return []
    baseline = before or {}
    changed: list[str] = []
    for path in sorted(output.iterdir()):
        if not path.is_file() or path.suffix.lower() != ".jar":
            continue
        if baseline.get(path.name) != _file_sha256(path):
            changed.append(path.name)
    return changed


def build_command(java: str, pasta_jar: Path, output: Path, plugin_jar: Path) -> list[str]:
    return [java, "-jar", str(pasta_jar), "--output", str(output), str(plugin_jar)]


def summarize(
    plugin_jar: Path,
    output: Path,
    pasta_jar: Path | None,
    patched: list[str],
    status: str,
    error: str | None = None,
) -> dict[str, object]:
    report: dict[str, object] = {
        "input": str(plugin_jar),
        "output_dir": str(output),
        "patched_files": patched,
        "pasta_jar": str(pasta_jar) if pasta_jar else None,
        "runtime_safety_warning": RUNTIME_WARNING,
        "status": status,
    }
    if error:
        report["error"] = error
    return report


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Patch a compiled Bukkit plugin JAR for Folia with the external pasta CLI.",
    )
    parser.add_argument("--jar", type=Path, help="Compiled plugin JAR to patch.")
    parser.add_argument("--pasta-jar", type=Path, help=f"pasta CLI JAR. Falls back to ${PASTA_ENV}.")
    parser.add_argument(
        "--download",
        metavar="URL",
        help=(
            "Download the pasta CLI JAR from HTTPS github.com / *.githubusercontent.com before patching. "
            "Requires --sha256 and a file no larger than 100 MB."
        ),
    )
    parser.add_argument(
        "--sha256",
        metavar="HASH",
        help="Expected SHA-256 of the --download file. Required with --download; verified before use.",
    )
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT, help="Output directory (default: patched-plugins).")
    parser.add_argument("--java", default="java", help="Java executable (default: java).")
    args = parser.parse_args(argv)

    output = args.output.resolve()
    plugin_jar = args.jar.resolve() if args.jar else None
    pasta_jar = resolve_pasta_jar(args.pasta_jar)

    if args.download:
        if not args.sha256:
            problem = "--download requires --sha256 HASH; refusing to run an unverified download"
            report = summarize(plugin_jar or Path(""), output, pasta_jar, [], "failed", problem)
            print(json.dumps(report, indent=2))
            print(problem, file=sys.stderr)
            return 2
        target = pasta_jar if pasta_jar is not None else cache_path()
        try:
            pasta_jar = download_pasta(args.download, target, args.sha256)
        except (OSError, ValueError) as exc:
            report = summarize(plugin_jar or Path(""), output, pasta_jar, [], "failed", f"download failed: {exc}")
            print(json.dumps(report, indent=2))
            return 2

    problems: list[str] = []
    if plugin_jar is None:
        problems.append("missing --jar: pass the compiled plugin JAR to patch")
    elif not plugin_jar.is_file():
        problems.append(f"input JAR not found: {plugin_jar}")
    if pasta_jar is None:
        problems.append(
            f"missing pasta CLI: pass --pasta-jar, set {PASTA_ENV}, or pass --download URL"
        )
    elif not pasta_jar.is_file():
        problems.append(f"pasta CLI JAR not found: {pasta_jar}")

    if problems:
        report = summarize(plugin_jar or Path(""), output, pasta_jar, [], "failed", "; ".join(problems))
        print(json.dumps(report, indent=2))
        for problem in problems:
            print(problem, file=sys.stderr)
        return 2

    assert plugin_jar is not None and pasta_jar is not None
    output.mkdir(parents=True, exist_ok=True)
    before = snapshot_jars(output)
    command = build_command(args.java, pasta_jar, output, plugin_jar)
    completed = RUNNER(command)
    stdout = completed.stdout or ""
    stderr = completed.stderr or ""
    if stdout:
        sys.stderr.write(stdout)
    if stderr:
        sys.stderr.write(stderr)

    patched = patched_jars(output, before)
    if completed.returncode != 0:
        report = summarize(
            plugin_jar,
            output,
            pasta_jar,
            patched,
            "failed",
            f"pasta exited with code {completed.returncode}",
        )
        print(json.dumps(report, indent=2))
        return 1

    if not patched:
        report = summarize(plugin_jar, output, pasta_jar, [], "failed", "pasta produced no patched JAR")
        print(json.dumps(report, indent=2))
        return 1

    report = summarize(plugin_jar, output, pasta_jar, patched, "patched")
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

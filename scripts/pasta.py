#!/usr/bin/env python3
"""Patch a compiled Bukkit plugin JAR for Folia with the external pasta tool.

This is the optional bytecode lane. Source conversion is the default lane and
is strictly better when sources exist; this script is for plugins shipped only
as compiled JARs. pasta is a separate MIT project and is not vendored here.

Standard library only. No network access unless --download is passed.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path
from typing import Callable, Sequence

Runner = Callable[..., subprocess.CompletedProcess[str]]
DEFAULT_OUTPUT = Path("patched-plugins")
PASTA_ENV = "PASTA_CLI_JAR"
PASTA_ASSET = "Folia-Phantom-CLI-2.0.0.jar"
RUNTIME_WARNING = (
    "Bytecode transformation cannot guarantee that every Bukkit plugin is Folia-safe. "
    "Test patched plugins on a staging server before production use."
)


def run_command(args: Sequence[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(list(args), capture_output=True, text=True, check=False)


RUNNER: Runner = run_command


def cache_path() -> Path:
    """Default download target. Kept outside the repo so JARs are never committed."""
    base = os.environ.get("XDG_CACHE_HOME")
    root = Path(base) if base else Path.home() / ".cache"
    return root / "folia-migrator" / PASTA_ASSET


def resolve_pasta_jar(explicit: Path | None) -> Path | None:
    if explicit is not None:
        return explicit
    env = os.environ.get(PASTA_ENV)
    return Path(env) if env else None


def download_pasta(url: str, destination: Path) -> Path:
    destination.parent.mkdir(parents=True, exist_ok=True)
    with urllib.request.urlopen(url, timeout=60) as response, destination.open("wb") as handle:
        shutil.copyfileobj(response, handle)
    return destination


def patched_jars(output: Path) -> list[str]:
    if not output.is_dir():
        return []
    return sorted(path.name for path in output.iterdir() if path.is_file() and path.suffix.lower() == ".jar")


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
        help="Download the pasta CLI JAR from this URL before patching. No other network access is performed.",
    )
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT, help="Output directory (default: patched-plugins).")
    parser.add_argument("--java", default="java", help="Java executable (default: java).")
    args = parser.parse_args(argv)

    output = args.output.resolve()
    plugin_jar = args.jar.resolve() if args.jar else None
    pasta_jar = resolve_pasta_jar(args.pasta_jar)

    if args.download:
        target = pasta_jar if pasta_jar is not None else cache_path()
        try:
            pasta_jar = download_pasta(args.download, target)
        except OSError as exc:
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
    command = build_command(args.java, pasta_jar, output, plugin_jar)
    completed = RUNNER(command)
    stdout = completed.stdout or ""
    stderr = completed.stderr or ""
    if stdout:
        sys.stderr.write(stdout)
    if stderr:
        sys.stderr.write(stderr)

    patched = patched_jars(output)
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

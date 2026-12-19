#!/usr/bin/env python3
"""Rewrite upstream repository links for a managed fork.

Dry-run by default: prints a unified diff. Pass --apply to write files.
CREDITS.md is never modified. Standard library only.
"""
from __future__ import annotations

import argparse
import difflib
import re
import sys
from pathlib import Path

SKIP_DIRS = {".git", ".gitfile", "build", "target", "node_modules", "patches", ".gradle", "out"}
REPO_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
NAME_RE = re.compile(r"^[A-Za-z0-9_.-]+$")


def _validate(repo: str, label: str) -> tuple[str, str]:
    if not REPO_RE.match(repo):
        raise ValueError(f"{label} must be OWNER/REPO, got: {repo!r}")
    owner, name = repo.split("/", 1)
    if owner in {".", ".."} or name in {".", ".."}:
        raise ValueError(f"{label} must be OWNER/REPO, got: {repo!r}")
    return owner, name


def _url_patterns(upstream: tuple[str, str]) -> list[re.Pattern[str]]:
    owner, name = upstream
    pair = rf"{re.escape(owner)}/{re.escape(name)}"
    # Keep the path suffix intact; only the owner/repo pair moves to the fork.
    return [
        re.compile(rf"(?i)(https?://github\.com/){pair}(?=[/?#\s.,;:)\"'<>\]`]|$)"),
        re.compile(rf"(?i)(https?://raw\.githubusercontent\.com/){pair}(?=[/?#\s.,;:)\"'<>\]`]|$)"),
        re.compile(rf"(?i)(https?://api\.github\.com/repos/){pair}(?=[/?#\s.,;:)\"'<>\]`]|$)"),
        re.compile(rf"(?i)(https?://img\.shields\.io/[^\s)\"'<>`]*?/){pair}(?=[/?#\s.,;:)\"'<>\]`]|$)"),
    ]


def rewrite_text(text: str, upstream: str, target: str, *, descriptor: bool = False) -> str:
    """Replace links that point at upstream with equivalent target links."""
    up = _validate(upstream, "upstream")
    new = _validate(target, "target")
    if up == new:
        return text
    new_pair = f"{new[0]}/{new[1]}"

    def repl(match: re.Match[str]) -> str:
        return match.group(1) + new_pair

    def fix_line(line: str) -> str:
        result = line
        for pattern in _url_patterns(up):
            result = pattern.sub(repl, result)
        return result

    if descriptor:
        website = f"https://github.com/{new_pair}"
        lines = text.splitlines(keepends=True)
        changed: list[str] = []
        for line in lines:
            match = re.match(r"^(\s*website\s*:\s*)([^#\r\n]*?)(\s*(?:#.*)?)(\r?\n?)$", line, re.IGNORECASE)
            if match:
                changed.append(f"{match.group(1)}{website}{match.group(3)}{match.group(4)}")
            else:
                changed.append(line)
        return "".join(changed)
    return "\n".join(fix_line(line) for line in text.split("\n"))


def candidate_files(root: Path) -> list[Path]:
    found: list[Path] = []
    for name in ("README.md", "plugin.yml", "paper-plugin.yml"):
        for path in root.rglob(name):
            if not path.is_file():
                continue
            if any(part in SKIP_DIRS for part in path.relative_to(root).parts):
                continue
            found.append(path)
    return sorted(set(found), key=lambda p: p.relative_to(root).as_posix())


def plan_rewrite(root: Path, upstream: str, target: str) -> list[tuple[Path, str, str]]:
    planned: list[tuple[Path, str, str]] = []
    for path in candidate_files(root):
        original = path.read_text(encoding="utf-8")
        descriptor = path.name in {"plugin.yml", "paper-plugin.yml"}
        updated = rewrite_text(original, upstream, target, descriptor=descriptor)
        if updated != original:
            planned.append((path, original, updated))
    return planned


def unified_diffs(root: Path, planned: list[tuple[Path, str, str]]) -> str:
    chunks: list[str] = []
    for path, original, updated in planned:
        rel = path.relative_to(root).as_posix()
        diff = difflib.unified_diff(
            original.splitlines(keepends=True),
            updated.splitlines(keepends=True),
            fromfile=f"a/{rel}",
            tofile=f"b/{rel}",
        )
        chunks.append(f"diff --git a/{rel} b/{rel}\n" + "".join(diff))
    return "".join(chunks)


def apply_rewrite(planned: list[tuple[Path, str, str]]) -> int:
    for path, _original, updated in planned:
        path.write_text(updated, encoding="utf-8", newline="\n")
    return len(planned)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Rewrite upstream GitHub links to a fork's owner/repo.")
    parser.add_argument("repo_dir", type=Path)
    parser.add_argument("--upstream", required=True, help="Upstream OWNER/REPO")
    parser.add_argument("--target", required=True, help="Fork OWNER/REPO")
    parser.add_argument("--apply", action="store_true", help="Write changes instead of printing a diff")
    args = parser.parse_args(argv)
    try:
        _validate(args.upstream, "upstream")
        _validate(args.target, "target")
        root = args.repo_dir.resolve()
        if not root.is_dir():
            raise FileNotFoundError(f"Repository directory not found: {args.repo_dir}")
        planned = plan_rewrite(root, args.upstream, args.target)
    except (ValueError, FileNotFoundError) as exc:
        print(str(exc), file=sys.stderr)
        return 2
    if not planned:
        print("No upstream links found; nothing to rewrite.")
        return 0
    if args.apply:
        count = apply_rewrite(planned)
        print(f"Rewrote links in {count} file(s).")
    else:
        sys.stdout.write(unified_diffs(root, planned))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

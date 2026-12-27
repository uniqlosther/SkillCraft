#!/usr/bin/env python3
"""Create or update a managed GitHub fork with GitFile and link rewrites.

Requires an authenticated `gh` CLI, a clean git checkout, and explicit --yes.
Never force-pushes and never rewrites upstream history. Standard library only.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Callable, Sequence

from rewrite_links import apply_rewrite, plan_rewrite, unified_diffs

Runner = Callable[..., subprocess.CompletedProcess[str]]
REPO_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
NAME_RE = re.compile(r"^[A-Za-z0-9_.-]+$")
UNAUTHENTICATED_LINE = "gh is not authenticated. Run `gh auth login`, then retry."


def run_command(args: Sequence[str], cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        list(args),
        cwd=str(cwd) if cwd else None,
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
        check=False,
    )


def _must(args: Sequence[str], cwd: Path | None = None, run: Runner = run_command) -> str:
    proc = run(args, cwd=cwd)
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout).strip()
        raise RuntimeError(f"Command failed ({proc.returncode}): {' '.join(args)}\n{detail}")
    return proc.stdout.strip()


def validate_repo(value: str, label: str) -> str:
    if not REPO_RE.match(value):
        raise ValueError(f"{label} must be OWNER/REPO, got: {value!r}")
    return value


def validate_name(value: str) -> str:
    if not NAME_RE.match(value) or value in {".", ".."}:
        raise ValueError(f"Invalid repository name: {value!r}")
    return value


def check_auth(run: Runner = run_command) -> bool:
    return run(["gh", "auth", "status"]).returncode == 0


def git_is_clean(root: Path, run: Runner = run_command) -> bool:
    proc = run(["git", "status", "--porcelain"], cwd=root)
    return proc.returncode == 0 and not proc.stdout.strip()


def get_owner(run: Runner = run_command) -> str:
    return _must(["gh", "api", "user", "--jq", ".login"], run=run)


def upstream_metadata(upstream: str, run: Runner = run_command) -> tuple[str, list[str]]:
    raw = _must(
        ["gh", "api", f"repos/{upstream}", "--jq", "{license: (.license.spdx_id // \"NOASSERTION\"), owner: .owner.login}"],
        run=run,
    )
    data = json.loads(raw)
    license_spdx = str(data.get("license") or "NOASSERTION")
    authors: list[str] = []
    owner = str(data.get("owner") or "")
    if owner:
        authors.append(owner)
    raw_contributors = run(["gh", "api", f"repos/{upstream}/contributors?per_page=100", "--jq", ".[].login"], None)
    if raw_contributors.returncode == 0:
        for login in raw_contributors.stdout.splitlines():
            login = login.strip()
            if login and login not in authors:
                authors.append(login)
    return license_spdx, authors


def ensure_fork(upstream: str, fork_name: str | None, run: Runner = run_command) -> tuple[str, str]:
    owner = get_owner(run=run)
    name = fork_name or upstream.split("/", 1)[1]
    target = f"{owner}/{name}"
    existing = run(["gh", "repo", "view", target, "--json", "parent", "--jq", ".parent.nameWithOwner // \"\""], None)
    if existing.returncode == 0:
        parent = existing.stdout.strip()
        if parent.lower() != upstream.lower():
            raise RuntimeError(f"{target} already exists and is not a fork of {upstream} (parent: {parent or 'none'}).")
        return target, owner
    args = ["gh", "repo", "fork", upstream, "--clone=false", "--remote=false"]
    if fork_name:
        args += ["--fork-name", fork_name]
    _must(args, run=run)
    return target, owner


def configure_remotes(root: Path, upstream: str, target: str, run: Runner = run_command) -> None:
    upstream_url = f"https://github.com/{upstream}.git"
    target_url = f"https://github.com/{target}.git"
    remotes = _must(["git", "remote"], cwd=root, run=run).splitlines()
    if "upstream" not in remotes:
        if "origin" in remotes:
            _must(["git", "remote", "rename", "origin", "upstream"], cwd=root, run=run)
            _must(["git", "remote", "set-url", "upstream", upstream_url], cwd=root, run=run)
        else:
            _must(["git", "remote", "add", "upstream", upstream_url], cwd=root, run=run)
    if "origin" not in _must(["git", "remote"], cwd=root, run=run).splitlines():
        _must(["git", "remote", "add", "origin", target_url], cwd=root, run=run)
    else:
        _must(["git", "remote", "set-url", "origin", target_url], cwd=root, run=run)
    _must(["git", "fetch", "upstream"], cwd=root, run=run)
    _must(["gh", "repo", "set-default", target], cwd=root, run=run)


PASTA_UPSTREAM = "https://github.com/Summer110622/pasta.git"
PASTA_DEFAULT_REF = "develop"
# Git ref used by GitFile: reject traversal, leading dashes, and empty segments.
PASTA_REF_RE = re.compile(r"(?!.*\.\.)[A-Za-z0-9][A-Za-z0-9._/-]*")
PASTA_CREDIT = (
    "\n## pasta (optional bytecode lane)\n\n"
    "pasta is MIT licensed, Copyright (c) 2026 MARVserver, and maintained independently at "
    "[`Summer110622/pasta`](https://github.com/Summer110622/pasta). "
    "Its JAR is downloaded, never committed: bytecode patching does not prove thread safety on Folia.\n"
)


def build_gitfile_config(root: Path, upstream: str, pasta_ref: str | None = None) -> dict[str, object]:
    sources: list[list[str]] = []
    for candidate in ("src", "pom.xml", "build.gradle", "build.gradle.kts", "settings.gradle", "settings.gradle.kts"):
        if (root / candidate).exists():
            sources.append([candidate, candidate])
    if not sources:
        raise RuntimeError("No `src` tree or build file found for GitFile sources mapping.")
    config: dict[str, object] = {
        "upstream": f"https://github.com/{upstream}.git",
        "refFile": "upstream.ref",
        "sources": sources,
        "patches": "patches",
    }
    if pasta_ref:
        config["pasta"] = {"upstream": PASTA_UPSTREAM, "ref": pasta_ref, "refFile": "pasta.ref"}
    return config


def resolve_upstream_ref(root: Path, upstream: str, run: Runner = run_command) -> str:
    if shutil.which("gitfile"):
        proc = run(["gitfile", "update-ref"], cwd=root)
        if proc.returncode == 0 and (root / "upstream.ref").is_file():
            return (root / "upstream.ref").read_text(encoding="utf-8").strip()
    sha = _must(["git", "ls-remote", f"https://github.com/{upstream}.git", "HEAD"], run=run).split()[0]
    (root / "upstream.ref").write_text(sha + "\n", encoding="utf-8", newline="\n")
    return sha


def license_is_known(license_spdx: str) -> bool:
    return license_spdx.strip().upper() not in {"", "NOASSERTION", "OTHER", "UNKNOWN"}


def credits_text(upstream: str, target: str, license_spdx: str, authors: list[str]) -> str:
    author_lines = "\n".join(f"- {author}" for author in authors) if authors else "- See upstream repository history"
    if license_is_known(license_spdx):
        license_note = (
            f"Upstream license: `{license_spdx}`. See the upstream repository's `LICENSE` file for full terms.\n"
            "Fork-only changes are documented in git history and are distributed under the same upstream license "
            "unless a file states otherwise.\n"
        )
    else:
        license_note = (
            f"Upstream license could not be determined automatically (GitHub reported `{license_spdx}`). "
            "Review the upstream repository's `LICENSE` file manually and replace this note before distributing. "
            "Do not assume fork-only changes carry the same license as upstream.\n"
        )
    return (
        "# Credits\n\n"
        f"This repository is a fork of [`{upstream}`](https://github.com/{upstream}); "
        f"fork maintained at [`{target}`](https://github.com/{target}).\n\n"
        "## Upstream authors and contributors\n\n"
        f"{author_lines}\n\n"
        "## Upstream license\n\n"
        f"{license_note}"
    )


def workflow_text() -> str:
    return (
        "name: Update upstream ref\n\n"
        "on:\n"
        "  schedule:\n"
        "    - cron: '0 6 * * *'\n"
        "  workflow_dispatch:\n\n"
        "permissions:\n"
        "  contents: write\n"
        "  pull-requests: write\n\n"
        "jobs:\n"
        "  update:\n"
        "    uses: ProjectUnified/GitFile/.github/workflows/update-upstream.yml@c41c7726ceada3dba2f9165aba6efe1211d7cd63\n"
        "    secrets: inherit\n\n"
        "# Uses GITHUB_TOKEN by default. PRs opened with GITHUB_TOKEN do not trigger\n"
        "# other workflows, so set UPDATE_TOKEN (fine-grained PAT with contents: write,\n"
        "# pull-requests: write) to run normal PR checks. See ProjectUnified/GitFile.\n"
    )


def write_fork_files(
    root: Path,
    upstream: str,
    target: str,
    upstream_ref: str,
    license_spdx: str,
    authors: list[str],
    pasta_ref: str | None = None,
) -> None:
    config = build_gitfile_config(root, upstream, pasta_ref)
    (root / "gitfile.json").write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8", newline="\n")
    (root / "upstream.ref").write_text(upstream_ref + "\n", encoding="utf-8", newline="\n")
    if pasta_ref:
        (root / "pasta.ref").write_text(pasta_ref + "\n", encoding="utf-8", newline="\n")
    (root / "patches").mkdir(exist_ok=True)
    gitignore = root / ".gitignore"
    existing = gitignore.read_text(encoding="utf-8") if gitignore.is_file() else ""
    lines = existing.splitlines()
    if ".gitfile/" not in lines:
        lines.append(".gitfile/")
    if pasta_ref and "pasta-cli.jar" not in lines:
        lines.append("pasta-cli.jar")
    gitignore.write_text("\n".join(lines).rstrip("\n") + "\n", encoding="utf-8", newline="\n")
    workflow = root / ".github" / "workflows" / "update-upstream.yml"
    workflow.parent.mkdir(parents=True, exist_ok=True)
    workflow.write_text(workflow_text(), encoding="utf-8", newline="\n")
    if not license_is_known(license_spdx):
        print(
            f"warning: upstream license could not be determined (got {license_spdx!r}); "
            "review the upstream LICENSE file manually before distributing.",
            file=sys.stderr,
        )
    credits = credits_text(upstream, target, license_spdx, authors)
    if pasta_ref:
        credits += PASTA_CREDIT
    (root / "CREDITS.md").write_text(credits, encoding="utf-8", newline="\n")


def push_to_fork(root: Path, branch: str, run: Runner = run_command) -> None:
    if branch in {"", "HEAD"}:
        branch = _must(["git", "rev-parse", "--abbrev-ref", "HEAD"], cwd=root, run=run)
    if branch in {"", "HEAD"}:
        raise RuntimeError("Checkout is detached; check out a branch before forking.")
    # Never --force: the fork must keep upstream history and normal fast-forward pushes.
    _must(["git", "push", "-u", "origin", branch], cwd=root, run=run)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Fork an upstream repo and prepare GitFile fork files.")
    parser.add_argument("--repo-dir", type=Path, default=Path("."))
    parser.add_argument("--upstream", required=True, help="Upstream OWNER/REPO")
    parser.add_argument("--fork-name", default=None, help="Optional new fork repository name")
    parser.add_argument("--yes", action="store_true", help="Confirm creating the fork and pushing")
    parser.add_argument(
        "--pasta",
        action="store_true",
        help="Also record the optional pasta bytecode-patch lane in the fork (ref defaults to develop)",
    )
    parser.add_argument("--pasta-ref", default=None, help="Pinned pasta git ref; implies --pasta")
    args = parser.parse_args(argv)
    try:
        upstream = validate_repo(args.upstream, "upstream")
        fork_name = validate_name(args.fork_name) if args.fork_name else None
        pasta_ref = args.pasta_ref or (PASTA_DEFAULT_REF if args.pasta else None)
        if pasta_ref is not None and not PASTA_REF_RE.fullmatch(pasta_ref):
            raise ValueError(f"Invalid --pasta-ref: {pasta_ref!r}")
        root = args.repo_dir.resolve()
        if not root.is_dir() or not (root / ".git").exists():
            raise RuntimeError(f"Not a git checkout: {root}")
        if not check_auth():
            print(UNAUTHENTICATED_LINE)
            return 2
        if not args.yes:
            print("Refusing without --yes: forking and pushing to GitHub are explicit actions.")
            return 2
        if not git_is_clean(root):
            raise RuntimeError("Working tree is not clean. Commit or stash changes before forking.")
        target, _owner = ensure_fork(upstream, fork_name)
        configure_remotes(root, upstream, target)
        license_spdx, authors = upstream_metadata(upstream)
        upstream_ref = resolve_upstream_ref(root, upstream)
        planned = plan_rewrite(root, upstream, target)
        diff = unified_diffs(root, planned)
        if diff:
            sys.stdout.write(diff)
        if planned:
            apply_rewrite(planned)
        write_fork_files(root, upstream, target, upstream_ref, license_spdx, authors, pasta_ref)
        _must(["git", "add", "-A"], cwd=root)
        if run_command(["git", "diff", "--cached", "--quiet"], cwd=root).returncode != 0:
            _must(["git", "commit", "-m", "Prepare managed fork for Folia migration"], cwd=root)
        push_to_fork(root, "")
        print(f"Fork ready: https://github.com/{target}")
        return 0
    except (ValueError, RuntimeError) as exc:
        print(str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())

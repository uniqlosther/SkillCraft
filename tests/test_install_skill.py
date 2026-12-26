"""Tests for the SkillCraft installer destinations and dry-run behavior."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import install_skill  # noqa: E402


def make_repo(base: Path) -> Path:
    repo = base / "repo"
    skill = repo / "skills" / "skillcraft"
    skill.mkdir(parents=True)
    (skill / "SKILL.md").write_text(
        "---\nname: skillcraft\ndescription: Demo. Use when testing.\n---\n\n# SkillCraft\n",
        encoding="utf-8",
    )
    (repo / "scripts").mkdir()
    (repo / "scripts" / "tool.py").write_text("print('ok')\n", encoding="utf-8")
    (repo / "references").mkdir()
    (repo / "references" / "note.md").write_text("# Note\n", encoding="utf-8")
    return repo


def test_claude_code_project_and_global_destinations(tmp_path: Path) -> None:
    repo = make_repo(tmp_path)
    project = install_skill.destinations("claude-code", "project", repo)
    assert project == [repo / ".claude" / "skills" / "skillcraft"]
    global_dest = install_skill.destinations("claude-code", "global", repo)
    assert global_dest == [Path.home() / ".claude" / "skills" / "skillcraft"]


def test_opencode_project_and_global_destinations(tmp_path: Path) -> None:
    repo = make_repo(tmp_path)
    project = install_skill.destinations("opencode", "project", repo)
    assert project == [repo / ".opencode" / "skills" / "skillcraft"]
    global_dest = install_skill.destinations("opencode", "global", repo)
    assert global_dest == [Path.home() / ".config" / "opencode" / "skills" / "skillcraft"]


def test_all_project_includes_agents_only_when_present(tmp_path: Path) -> None:
    repo = make_repo(tmp_path)
    assert len(install_skill.destinations("all", "project", repo)) == 2
    (repo / ".agents").mkdir()
    assert len(install_skill.destinations("all", "project", repo)) == 3


def test_dry_run_prints_targets_and_writes_nothing(tmp_path: Path) -> None:
    repo = make_repo(tmp_path)
    before = sorted(path.relative_to(repo) for path in repo.rglob("*"))
    result = subprocess.run(
        [
            sys.executable,
            str(ROOT / "scripts" / "install_skill.py"),
            "--target",
            "all",
            "--scope",
            "project",
            "--dry-run",
            "--repo-root",
            str(repo),
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert result.returncode == 0, result.stderr
    lines = [line for line in result.stdout.splitlines() if line.strip()]
    assert lines
    assert all("skillcraft" in line for line in lines)
    assert all("would install" in line for line in lines)
    assert sorted(path.relative_to(repo) for path in repo.rglob("*")) == before


def test_install_copies_without_writing_outside_destination(tmp_path: Path) -> None:
    repo = make_repo(tmp_path)
    target = repo / ".claude" / "skills" / "skillcraft"
    before = {path.relative_to(repo) for path in repo.rglob("*") if path.is_file()}
    assert install_skill.install(repo, "claude-code", "project", False) == 0
    assert (target / "SKILL.md").is_file()
    assert (target / "scripts" / "tool.py").is_file()
    assert (target / "references" / "note.md").is_file()
    after = {path.relative_to(repo) for path in repo.rglob("*") if path.is_file()}
    added = after - before
    assert added
    assert all(target.relative_to(repo) in path.parents for path in added)


def test_missing_source_exits_two(tmp_path: Path) -> None:
    repo = make_repo(tmp_path)
    (repo / "skills" / "skillcraft" / "SKILL.md").unlink()
    result = subprocess.run(
        [
            sys.executable,
            str(ROOT / "scripts" / "install_skill.py"),
            "--target",
            "claude-code",
            "--scope",
            "project",
            "--repo-root",
            str(repo),
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert result.returncode == 2

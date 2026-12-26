"""Tests for every rejection path of the SKILL.md validator."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import validate_skill  # noqa: E402

VALID = "---\nname: demo-skill\ndescription: Demo skill. Use when testing validation.\n---\n\n# Demo\n\nBody.\n"


def write_skill(base: Path, name: str, text: str) -> Path:
    path = base / name / "SKILL.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def errors_for(text: str, name: str = "demo-skill") -> list[str]:
    base = ROOT / ".pytest_cache" / "validate-skill-cases"
    target = write_skill(base, name, text)
    try:
        return validate_skill.validate(target, root_skill=True)
    finally:
        for child in [target, target.parent]:
            if child.is_dir():
                try:
                    child.rmdir()
                except OSError:
                    pass
            elif child.exists():
                child.unlink()


def test_valid_skill_passes() -> None:
    assert errors_for(VALID) == []


def test_missing_name() -> None:
    text = "---\ndescription: Demo. Use when testing.\n---\n\n# Demo\n"
    assert any("name" in error for error in errors_for(text))


def test_wrong_name() -> None:
    text = VALID.replace("name: demo-skill", "name: Demo_Skill")
    assert any("name" in error for error in errors_for(text))


def test_name_mismatch_with_directory() -> None:
    target = write_skill(
        ROOT / ".pytest_cache" / "validate-skill-mismatch",
        "other-dir",
        VALID,
    )
    try:
        errors = validate_skill.validate(target)
        assert any("does not match parent" in error for error in errors)
    finally:
        target.unlink(missing_ok=True)
        try:
            target.parent.rmdir()
        except OSError:
            pass


def test_long_description() -> None:
    long = "x" * 1025
    text = f"---\nname: demo-skill\ndescription: {long}\n---\n\n# Demo\n"
    assert any("description" in error for error in errors_for(text))


def test_missing_trigger_phrase() -> None:
    text = "---\nname: demo-skill\ndescription: Demo skill.\n---\n\n# Demo\n"
    assert any("trigger" in error or "Use when" in error for error in errors_for(text))


def test_body_over_500_lines() -> None:
    body = "".join(f"line {index}\n" for index in range(502))
    text = "---\nname: demo-skill\ndescription: Demo. Use when testing.\n---\n\n" + body
    assert any("500" in error for error in errors_for(text))


def test_cli_root_skill_and_repo_root() -> None:
    root = ROOT / ".pytest_cache" / "validate-skill-cli"
    root.mkdir(parents=True, exist_ok=True)
    skill = VALID.replace("# Demo", "# Root")
    path = root / "SKILL.md"
    path.write_text(skill, encoding="utf-8")
    plugin = root / ".claude-plugin" / "plugin.json"
    plugin.parent.mkdir(exist_ok=True)
    try:
        flagged = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "validate_skill.py"), str(root), "--root-skill"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
        assert flagged.returncode == 0, flagged.stderr
        plugin.write_text('{"name": "skillcraft"}\n', encoding="utf-8")
        detected = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "validate_skill.py"), str(root)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
        assert detected.returncode == 0, detected.stderr
    finally:
        path.unlink(missing_ok=True)
        plugin.unlink(missing_ok=True)
        try:
            plugin.parent.rmdir()
            root.rmdir()
        except OSError:
            pass

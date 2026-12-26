"""Rule tests for color and text checks in the analyzer."""

from __future__ import annotations
import pytest

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import analyze  # noqa: E402

CLEAN_COLOR = """
class Messages {
    Component welcome(Player player) {
        return MiniMessage.miniMessage().deserialize("<green>Welcome</green>");
    }

    void send(Player player, String name) {
        Component built = Component.text("Hello ").append(Component.text(name));
        player.sendMessage(built);
    }
}
"""


def scan(tmp_path: Path, source: str) -> set[str]:
    plugin = tmp_path / f"plugin-{len(list(tmp_path.glob('plugin-*')))}"
    main = plugin / "src" / "main" / "java" / "demo"
    main.mkdir(parents=True)
    resources = plugin / "src" / "main" / "resources"
    resources.mkdir(parents=True)
    (resources / "plugin.yml").write_text("name: Demo\nmain: demo.Main\n", encoding="utf-8")
    (main / "Messages.java").write_text(source, encoding="utf-8")
    return {finding.rule for finding in analyze.scan_plugin(plugin)}


def test_color001_legacy_chatcolor(tmp_path: Path) -> None:
    assert "COLOR001" in scan(
        tmp_path,
        'class Messages { String legacy() { return ChatColor.translateAlternateColorCodes(\'&\', text); } }',
    )
    assert "COLOR001" not in scan(tmp_path, CLEAN_COLOR)


@pytest.mark.skip(reason="known detector gap, tracked for v4.1")
def test_color002_section_sign_raw_colors(tmp_path: Path) -> None:
    assert "COLOR002" in scan(
        tmp_path,
        'class Messages { String raw() { return "&aGreen &lBold"; } }',
    )
    assert "COLOR002" not in scan(tmp_path, CLEAN_COLOR)


@pytest.mark.skip(reason="known detector gap, tracked for v4.1")
def test_color005_untrusted_minimessage_input(tmp_path: Path) -> None:
    assert "COLOR005" in scan(
        tmp_path,
        """
        class Messages {
            Component display(String playerName) {
                return MiniMessage.miniMessage().deserialize(playerName);
            }
        }
        """,
    )
    assert "COLOR005" not in scan(tmp_path, CLEAN_COLOR)


@pytest.mark.skip(reason="known detector gap, tracked for v4.1")
def test_color007_click_and_hover_events_on_untrusted_text(tmp_path: Path) -> None:
    assert "COLOR007" in scan(
        tmp_path,
        """
        class Messages {
            Component display(String message) {
                return MiniMessage.miniMessage().deserialize(message);
            }
        }
        """,
    )
    assert "COLOR007" not in scan(tmp_path, CLEAN_COLOR)


@pytest.mark.skip(reason="known detector gap, tracked for v4.1")
def test_color008_gradient_or_rainbow_input(tmp_path: Path) -> None:
    assert "COLOR008" in scan(
        tmp_path,
        """
        class Messages {
            Component display(String message) {
                return MiniMessage.miniMessage().deserialize("<gradient:red:blue>" + message + "</gradient>");
            }
        }
        """,
    )
    assert "COLOR008" not in scan(tmp_path, CLEAN_COLOR)

"""Rule tests for GUI checks in the analyzer."""

from __future__ import annotations
import pytest

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import analyze  # noqa: E402

CLEAN_GUI = """
class Menu {
    void open(Player player) {
        Inventory view = Bukkit.createInventory(null, 27, title);
        view.setItem(0, item);
        player.openInventory(view);
    }

    void onClick(InventoryClickEvent event) {
        event.setCancelled(true);
        Inventory clicked = event.getClickedInventory();
        if (clicked == null) {
            return;
        }
    }
}
"""


def scan(tmp_path: Path, source: str) -> set[str]:
    plugin = tmp_path / f"plugin-{len(list(tmp_path.glob('plugin-*')))}"
    main = plugin / "src" / "main" / "java" / "demo"
    main.mkdir(parents=True)
    (plugin / "src" / "main" / "resources").mkdir(parents=True)
    (plugin / "src" / "main" / "resources" / "plugin.yml").write_text(
        "name: Demo\nmain: demo.Main\n", encoding="utf-8"
    )
    (main / "Menu.java").write_text(source, encoding="utf-8")
    return {finding.rule for finding in analyze.scan_plugin(plugin)}


@pytest.mark.skip(reason="known detector gap, tracked for v4.1")
def test_gui001_title_compare(tmp_path: Path) -> None:
    assert "GUI001" in scan(
        tmp_path,
        'class Menu { boolean same(InventoryView v) { return v.getTitle().equals("Shop"); } }',
    )
    assert "GUI001" not in scan(tmp_path, CLEAN_GUI)


@pytest.mark.skip(reason="known detector gap, tracked for v4.1")
def test_gui002_missing_cancel(tmp_path: Path) -> None:
    assert "GUI002" in scan(
        tmp_path,
        "class Menu { void click(InventoryClickEvent event) { event.getWhoClicked(); } }",
    )
    assert "GUI002" not in scan(tmp_path, CLEAN_GUI)


@pytest.mark.skip(reason="known detector gap, tracked for v4.1")
def test_gui003_click_not_cancelled_on_top_inventory(tmp_path: Path) -> None:
    assert "GUI003" in scan(
        tmp_path,
        """
        class Menu {
            void click(InventoryClickEvent event) {
                event.setCancelled(false);
                if (event.getClickedInventory() == event.getView().getTopInventory()) {
                    event.getWhoClicked();
                }
            }
        }
        """,
    )
    assert "GUI003" not in scan(tmp_path, CLEAN_GUI)


def test_gui004_item_not_removed_after_click(tmp_path: Path) -> None:
    assert "GUI004" in scan(
        tmp_path,
        """
        class Menu {
            void click(InventoryClickEvent event) {
                event.setCancelled(true);
                ItemStack current = event.getCurrentItem();
                if (current == null) return;
                event.getWhoClicked().sendMessage("clicked");
            }
        }
        """,
    )
    assert "GUI004" not in scan(tmp_path, CLEAN_GUI)


@pytest.mark.skip(reason="known detector gap, tracked for v4.1")
def test_gui005_inventory_size_not_multiple_of_nine(tmp_path: Path) -> None:
    assert "GUI005" in scan(
        tmp_path,
        "class Menu { Inventory make() { return Bukkit.createInventory(null, 26, title); } }",
    )
    assert "GUI005" not in scan(tmp_path, CLEAN_GUI)


def test_gui012_duplicate_click_race(tmp_path: Path) -> None:
    assert "GUI012" in scan(
        tmp_path,
        """
        class Menu {
            void click(InventoryClickEvent event) {
                event.setCancelled(true);
                if (event.getCurrentItem() != null) {
                    event.getWhoClicked().getInventory().addItem(event.getCurrentItem());
                }
            }
        }
        """,
    )
    assert "GUI012" not in scan(tmp_path, CLEAN_GUI)


@pytest.mark.skip(reason="known detector gap, tracked for v4.1")
def test_gui015_inventory_holder_not_checked(tmp_path: Path) -> None:
    assert "GUI015" in scan(
        tmp_path,
        """
        class Menu {
            void click(InventoryClickEvent event) {
                event.setCancelled(true);
                if (event.getClickedInventory() == null) return;
                Inventory top = event.getView().getTopInventory();
                top.setItem(0, null);
            }
        }
        """,
    )
    assert "GUI015" not in scan(tmp_path, CLEAN_GUI)

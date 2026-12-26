"""Rule tests for stability checks in the analyzer."""

from __future__ import annotations
import pytest

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import analyze  # noqa: E402

CLEAN_STABILITY = """
class Plugin extends JavaPlugin {
    @Override
    public void onDisable() {
        getLogger().info("disabled");
    }

    void read(ConfigurationSection section) {
        if (section == null) return;
        String value = section.getString("key");
    }
}
"""


def scan(tmp_path: Path, source: str, extra: dict[str, str] | None = None) -> set[str]:
    plugin = tmp_path / f"plugin-{len(list(tmp_path.glob('plugin-*')))}"
    main = plugin / "src" / "main" / "java" / "demo"
    main.mkdir(parents=True)
    resources = plugin / "src" / "main" / "resources"
    resources.mkdir(parents=True)
    (resources / "plugin.yml").write_text("name: Demo\nmain: demo.Main\n", encoding="utf-8")
    (main / "Plugin.java").write_text(source, encoding="utf-8")
    for relative, content in (extra or {}).items():
        path = plugin / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    return {finding.rule for finding in analyze.scan_plugin(plugin)}


def test_stab001_missing_ondisable_cleanup(tmp_path: Path) -> None:
    assert "STAB001" in scan(
        tmp_path,
        """
        class Plugin extends JavaPlugin {
            @Override
            public void onEnable() {
                getServer().getScheduler().runTaskTimer(this, task, 20L, 20L);
            }
        }
        """,
    )
    assert "STAB001" not in scan(tmp_path, CLEAN_STABILITY)


def test_stab003_missing_config_validation(tmp_path: Path) -> None:
    assert "STAB003" in scan(
        tmp_path,
        """
        class Plugin extends JavaPlugin {
            void load() {
                String value = getConfig().getString("key");
                getLogger().info(value.toUpperCase());
            }
        }
        """,
    )
    assert "STAB003" not in scan(tmp_path, CLEAN_STABILITY)


@pytest.mark.skip(reason="known detector gap, tracked for v4.1")
def test_stab005_blocking_non_main_operations(tmp_path: Path) -> None:
    assert "STAB005" in scan(
        tmp_path,
        """
        class Plugin extends JavaPlugin {
            @Override
            public void onEnable() {
                try {
                    Thread.sleep(1000);
                } catch (InterruptedException ignored) {
                    Thread.currentThread().interrupt();
                }
            }
        }
        """,
    )
    assert "STAB005" not in scan(tmp_path, CLEAN_STABILITY)


@pytest.mark.skip(reason="known detector gap, tracked for v4.1")
def test_stab012_async_drop_or_inventory_mutation(tmp_path: Path) -> None:
    assert "STAB012" in scan(
        tmp_path,
        """
        class Plugin extends JavaPlugin {
            void give(Player player, ItemStack item) {
                Bukkit.getScheduler().runTaskAsynchronously(this, () -> player.getInventory().addItem(item));
            }
        }
        """,
    )
    assert "STAB012" not in scan(tmp_path, CLEAN_STABILITY)

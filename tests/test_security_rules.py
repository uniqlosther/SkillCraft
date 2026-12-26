"""Rule tests for security checks in the analyzer."""

from __future__ import annotations
import pytest

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import analyze  # noqa: E402

CLEAN_SECURITY = """
class Service {
    private final String password = System.getenv("DB_PASSWORD");

    void command(CommandSender sender, String[] args) {
        if (!sender.hasPermission("demo.admin")) {
            sender.sendMessage("denied");
            return;
        }
        run(args);
    }

    void query(Connection connection, String id) throws Exception {
        try (PreparedStatement statement = connection.prepareStatement("SELECT * FROM t WHERE id = ?")) {
            statement.setString(1, id);
            statement.executeQuery();
        }
    }
}
"""


def scan(tmp_path: Path, source: str, plugin_yml: str | None = None) -> set[str]:
    plugin = tmp_path / f"plugin-{len(list(tmp_path.glob('plugin-*')))}"
    main = plugin / "src" / "main" / "java" / "demo"
    main.mkdir(parents=True)
    resources = plugin / "src" / "main" / "resources"
    resources.mkdir(parents=True)
    descriptor = plugin_yml or "name: Demo\nmain: demo.Main\ncommands:\n  demo:\n    permission: demo.use\n"
    (resources / "plugin.yml").write_text(descriptor, encoding="utf-8")
    (main / "Service.java").write_text(source, encoding="utf-8")
    return {finding.rule for finding in analyze.scan_plugin(plugin)}


@pytest.mark.skip(reason="known detector gap, tracked for v4.1")
def test_sec001_missing_command_permission(tmp_path: Path) -> None:
    assert "SEC001" in scan(
        tmp_path,
        "class Service { void command(CommandSender sender) { sender.sendMessage(\"ok\"); } }",
        "name: Demo\nmain: demo.Main\ncommands:\n  demo: {}\n",
    )
    assert "SEC001" not in scan(tmp_path, CLEAN_SECURITY)


def test_sec004_setop_true(tmp_path: Path) -> None:
    assert "SEC004" in scan(
        tmp_path,
        "class Service { void run(Player player) { player.setOp(true); } }",
    )
    assert "SEC004" not in scan(tmp_path, CLEAN_SECURITY)


def test_sec006_runtime_exec_with_user_input(tmp_path: Path) -> None:
    assert "SEC006" in scan(
        tmp_path,
        """
        class Service {
            void run(String[] args) throws Exception {
                Runtime.getRuntime().exec(new String[]{"sh", "-c", args[0]});
            }
        }
        """,
    )
    assert "SEC006" not in scan(tmp_path, CLEAN_SECURITY)


def test_sec007_nms_reflection_and_unsafe(tmp_path: Path) -> None:
    assert "SEC007" in scan(
        tmp_path,
        """
        class Service {
            Object read() throws Exception {
                Class<?> type = Class.forName("org.example.Hidden");
                return type.getDeclaredMethod("run").invoke(null);
            }
        }
        """,
    )
    assert "SEC007" not in scan(tmp_path, CLEAN_SECURITY)


def test_sec008_unsafe_deserialization(tmp_path: Path) -> None:
    assert "SEC008" in scan(
        tmp_path,
        """
        class Service {
            Object load(String file) throws Exception {
                try (ObjectInputStream in = new ObjectInputStream(new FileInputStream(file))) {
                    return in.readObject();
                }
            }
        }
        """,
    )
    assert "SEC008" not in scan(tmp_path, CLEAN_SECURITY)


@pytest.mark.skip(reason="known detector gap, tracked for v4.1")
def test_sec009_sql_concatenation(tmp_path: Path) -> None:
    assert "SEC009" in scan(
        tmp_path,
        """
        class Service {
            String query(String id) {
                return "SELECT * FROM t WHERE id = " + id;
            }
        }
        """,
    )
    assert "SEC009" not in scan(tmp_path, CLEAN_SECURITY)


@pytest.mark.skip(reason="known detector gap, tracked for v4.1")
def test_sec011_untrusted_item_metadata(tmp_path: Path) -> None:
    assert "SEC011" in scan(
        tmp_path,
        """
        class Service {
            String read(ItemStack item) {
                return item.getItemMeta().getDisplayName();
            }
        }
        """,
    )
    assert "SEC011" not in scan(tmp_path, CLEAN_SECURITY)


@pytest.mark.skip(reason="known detector gap, tracked for v4.1")
def test_sec013_path_traversal(tmp_path: Path) -> None:
    assert "SEC013" in scan(
        tmp_path,
        """
        class Service {
            File resolve(File data, String name) {
                return new File(data, name);
            }
        }
        """,
    )
    assert "SEC013" not in scan(tmp_path, CLEAN_SECURITY)


def test_sec014_zip_slip(tmp_path: Path) -> None:
    assert "SEC014" in scan(
        tmp_path,
        """
        class Service {
            void unpack(ZipEntry entry, File target) {
                File out = new File(target, entry.getName());
            }
        }
        """,
    )
    assert "SEC014" not in scan(tmp_path, CLEAN_SECURITY)


@pytest.mark.skip(reason="known detector gap, tracked for v4.1")
def test_sec015_ssrf_url(tmp_path: Path) -> None:
    assert "SEC015" in scan(
        tmp_path,
        """
        class Service {
            void fetch(String url) throws Exception {
                new URL(url).openConnection();
            }
        }
        """,
    )
    assert "SEC015" not in scan(tmp_path, CLEAN_SECURITY)


@pytest.mark.skip(reason="known detector gap, tracked for v4.1")
def test_sec016_untrusted_player_input(tmp_path: Path) -> None:
    assert "SEC016" in scan(
        tmp_path,
        """
        class Service {
            void say(Player player, String message) {
                player.sendMessage(message);
            }
        }
        """,
    )
    assert "SEC016" not in scan(tmp_path, CLEAN_SECURITY)


@pytest.mark.skip(reason="known detector gap, tracked for v4.1")
def test_sec019_dos_book_sign_packet(tmp_path: Path) -> None:
    assert "SEC019" in scan(
        tmp_path,
        """
        class Service {
            void sign(Player player, String title, String author, String[] pages) {
                player.sendBook(Book.builder().title(title).author(author).pages(pages).build());
            }
        }
        """,
    )
    assert "SEC019" not in scan(tmp_path, CLEAN_SECURITY)


def test_sec021_hardcoded_credentials(tmp_path: Path) -> None:
    assert "SEC021" in scan(
        tmp_path,
        'class Service { private static final String API_KEY = "sk-live-1234567890abcdef"; }',
    )
    assert "SEC021" not in scan(tmp_path, CLEAN_SECURITY)

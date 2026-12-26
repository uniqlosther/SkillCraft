# Color and text

Reference for `COLOR001`-`COLOR014`. Scan with `python scripts/analyze.py <dir> --category COLOR`. Target is Adventure Components and MiniMessage on Paper/Folia; Spigot fallback path stays compiled only where the project needs it.

## Rule index

| Rule | Sev | Detects | Fix | Flag |
|---|---|---|---|---|
| COLOR001 | medium | `ChatColor` usage | Replace with Components or MiniMessage. | [A] |
| COLOR002 | medium | `§` section-sign color literals | Remove; build Components or MiniMessage. | [A] |
| COLOR003 | low | `LegacyComponentSerializer` used without a migration need | Keep legacy conversion only at untrusted/external boundaries. | [A] |
| COLOR004 | low | Raw JSON text components | Use `Component` builders or MiniMessage. | [A] |
| COLOR005 | medium | Unclosed MiniMessage tag | Close every tag; validate before sending. | [A] |
| COLOR006 | high | Untrusted input parsed as MiniMessage | Never parse player input; wrap player text with `Component.text(...)`. | [A] |
| COLOR007 | low | Ampersand color codes in config messages | Migrate config values to MiniMessage and update parsing. | [A] |
| COLOR008 | low | Color change without a reset | Reset decoration/color explicitly or use MiniMessage tags. | [A] |
| COLOR009 | low | Hex color without a leading `#` | Use `#RRGGBB`. | [A] |
| COLOR010 | medium | `translateAlternateColorCodes` call | Remove and migrate to Components. | [A] |
| COLOR011 | medium | Adventure not shaded/relocated in a shade setup | Shadow `net.kyori:adventure-*` or rely on the server API consistently; relocate when bundling to avoid conflicts. | [A] |
| COLOR012 | low | Component built by string concatenation | Use `Component.text(...)` and `append`, never string building. | [A] |
| COLOR013 | medium | Title/subtitle with legacy codes | Send Components via Adventure `showTitle`/`Title.title`. | [A] |
| COLOR014 | low | Book pages with legacy codes | Store pages as Components/MiniMessage strings and deserialize for display. | [A] |

## Migration mapping

| Legacy | MiniMessage | Component |
|---|---|---|
| `ChatColor.RED` / `§c` | `<red>` | `NamedTextColor.RED` |
| `ChatColor.BOLD` / `§l` | `<bold>` | `TextDecoration.BOLD` |
| `ChatColor.RESET` / `§r` | `<reset>` | `Component.empty()` / decoration `false` |
| `&#RRGGBB` | `<#RRGGBB>` | `TextColor.color(0xRRGGBB)` |
| `&a` style config | `<green>` | — |

Adventure is already on Paper's classpath; decide between relying on the server's Adventure and shading your own. Do not ship two unrelocated Adventure copies (`COLOR011`). Check the build file for the shade plugin before changing it.

## Safe parse boundary (COLOR006)

Before:

```java
player.sendMessage(MiniMessage.miniMessage().deserialize(player.getName() + ": " + args[0]));
```

After:

```java
Component message = Component.text(player.getName() + ": ").append(Component.text(args[0]));
player.sendMessage(message);
```

Only configuration read from the server owner (messages.yml, admin settings) may pass through `MiniMessage.miniMessage().deserialize(...)`. Player input goes through `Component.text(...)`. That prevents tag injection and unknown-tag errors.

## Titles and messages

```java
Component title = MiniMessage.miniMessage().deserialize("<gold><bold>Welcome</bold></gold>");
player.showTitle(Title.title(title, Component.empty()));
```

All config text is parsed once at load and cached as `Component`, not re-parsed per send. This also keeps MiniMessage parsing off hot paths.

## Legacy serializers (COLOR003)

`LegacyComponentSerializer` belongs only at boundaries where legacy text comes from outside the plugin: third-party chat formats, uploaded content, old databases read during a migration. Do not leave it in the send path.

## Analyzer expectations

- `COLOR001` fires on `ChatColor.` references in source.
- `COLOR002` fires on section-sign escapes in string literals.
- `COLOR005` is a heuristic check for unbalanced tags in MiniMessage string literals; confirm before editing.
- `COLOR006` fires when a non-literal expression is passed to `deserialize`.
- These are static patterns; they do not prove rendering, clipping, or font behavior at runtime.

## Verify

1. Compile against the project's API version.
2. Search the converted sources for `ChatColor` and `§`.
3. Send title, action bar, chat, item name/lore, and book pages in a test server.
4. Confirm a player name containing `<red>` appears literally, not as red text.

## See also

- `references/gui-patterns.md` — item names, lore, titles
- `references/migration-patterns.md` — boundary and dependency rules
- `references/source-notes.md` — fetched sources and `UNVERIFIED:` notes

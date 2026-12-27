# Color and text

Reference for `COLOR001`-`COLOR014`. Scan with `python scripts/analyze.py <dir> --category COLOR`. Target is Adventure Components and MiniMessage on Paper/Folia; Spigot fallback path stays compiled only where the project needs it.

## Rule index

<!-- RULEBOOK:COLOR:START -->
| ID | Sev | Title | Fix | Flag |
|---|---|---|---|---|
| COLOR001 | medium | No ChatColor or section-sign codes in new code | Replace ChatColor and section-sign codes with Adventure Components or MiniMessage. | [A] |
| COLOR002 | low | Hex colors #RRGGBB are supported | Use MiniMessage hex syntax <#RRGGBB> instead of legacy ampersand-hash codes. | [A] |
| COLOR003 | low | Gradients used for branding | Use <gradient:#start:#end> for branded headings. | [M] |
| COLOR004 | low | Rainbow and transition used sparingly | Avoid overusing <rainbow> and <transition>; keep text readable. | [M] |
| COLOR005 | high | Player input inserted with Placeholder.unparsed | Insert player input with Placeholder.unparsed(name, input), never by concatenating it into the template. | [A] |
| COLOR006 | medium | Trusted components inserted with Placeholder.component | Use Placeholder.component only for trusted Component values, never for raw player text. | [A] |
| COLOR007 | high | Never parse player input as MiniMessage | Escape tags with MiniMessage.miniMessage().escapeTags(input) or use Placeholder.unparsed. | [A] |
| COLOR008 | high | Strip click, hover and insertion from player-controlled output | Strip click/hover/insertion tags and use Placeholder.unparsed before sending player text. | [A] |
| COLOR009 | medium | Legacy config migrated once via LegacyComponentSerializer | Migrate legacy strings once at config load with LegacyComponentSerializer. | [M] |
| COLOR010 | low | Use ComponentLogger for plugin logs | Log with ComponentLogger and Adventure Components instead of legacy color codes. | [A] |
| COLOR011 | medium | Title, BossBar, ActionBar and Sound use Adventure | Send titles, action bars, boss bars, and sounds through Adventure APIs. | [A] |
| COLOR012 | medium | Item displayName and lore use Component | Use editMeta(meta -> meta.displayName(Component.text(...))) and Component lore. | [A] |
| COLOR013 | low | Use TextDisplay or ItemDisplay for holograms | Prefer TextDisplay/ItemDisplay entities over armor stands and legacy name tags. | [M] |
| COLOR014 | low | Use DataComponentTypes for modern item data | Use DataComponentTypes and ItemStack#setData rather than raw NBT strings. | [M] |
<!-- RULEBOOK:COLOR:END -->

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

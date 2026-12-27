---
name: skillcraft
description: Make Minecraft Bukkit, Paper, Spigot, and Folia plugins better. Use when asked to port a plugin to Folia, audit or harden plugin code, fix scheduler or security issues, build inventory GUIs, migrate legacy color codes to MiniMessage, optimize hot paths, or fork an upstream plugin with GitFile. Scans source for 131 static rules, converts to Paper/Folia APIs with Spigot fallback, and verifies with tests and a manual checklist.
---

# SkillCraft

The plugin-quality bench for Minecraft servers. One skill, nine modes, 131 rules, one analyzer.

Use this skill for any of these requests:

- "port to Folia", "make this plugin Folia-supported", "fix Folia compatibility"
- "audit this plugin", "harden it", "review my plugin"
- "build a GUI", "make a menu", "add a custom inventory"
- "convert ChatColor", "use MiniMessage", "fix the colors"
- "optimize this", "make it faster", "cut tick time"
- "fork this plugin", "update our fork from upstream", "pull upstream fixes"
- "decompile this plugin", "can you read a closed-source plugin"
- "make this plugin better" (default: audit first, then build or convert)

Work in this order. Do not skip a step.

1. Acquire
2. Baseline
3. Inventory
4. Scan
5. Plan
6. Convert and fix
7. Harden
8. Optimize
9. Structure
10. GUI and color
11. Verify
12. Report
13. Optional: fork or bytecode

## Modes

| Mode | Trigger | What ships |
|---|---|---|
| `port` | "port to Folia", "make it Folia-supported" | Full 13-phase port: conversion, SchedulerFacade, fallback branch, descriptor flag last, tests, manual Folia checklist |
| `audit` | "audit", "review", "make it better" | Read-only scan report grouped by family with fixes; default entry point |
| `build` | "build a plugin", "add a feature" | New feature or plugin in the target stack, with tests |
| `gui` | "build a GUI", "make a menu" | InventoryHolder-based menus, pagination, click guards, MiniMessage titles |
| `color` | "convert ChatColor", "use MiniMessage" | Components/MiniMessage rewrite, boundary deserializer, no legacy codes |
| `harden` | "harden", "secure this plugin" | Security pass over SEC001-SEC030 plus stability fixes |
| `optimize` | "optimize", "make it faster" | Spark-measured hot-path fixes; `spark-measured:` note records before/after |
| `fork` | "fork this plugin", "sync our fork" | Fork workflow via GitFile `update-upstream.yml`, attribution preserved |
| `bytecode` | "decompile", "read this closed-source plugin" | `pasta` external-JAR lane (source-less plugins only), output in `work/` |

Default "make this plugin better": run `audit`, report findings, then proceed with `port`/`build`/`harden`/`optimize` as the findings dictate. Never silently rewrite.

## Workflow

### 1. Acquire

Confirm the plugin source directory exists and contains at least one `.java` file and a `plugin.yml` or `paper-plugin.yml`. Read the build file (`pom.xml`, `build.gradle`, `build.gradle.kts`) to learn Java level, Paper/Spigot API version, and dependencies. For a remote repo, clone it into the working directory. For a source-less JAR, ask before entering the `bytecode` lane.

### 2. Baseline

Run the analyzer before changing anything:

```bash
python scripts/analyze.py <plugin-dir>
python scripts/analyze.py <plugin-dir> --json > baseline.json
```

Save the JSON baseline. Exit code 0 means no findings, 1 means findings, 2 means a tool error. Never treat the analyzer as proof of runtime safety; it is heuristic.

### 3. Inventory

List main class, listeners, commands, schedulers, config keys, database access, GUI code, text/color pipelines, and static mutable state. Note the packaging: plain plugin, Maven/Gradle, shaded dependencies. Check for Folia markers already present (`RegionizedServer`, `getGlobalRegionScheduler`, `folia-supported`).

### 4. Scan

Read the analyzer output by family. For every finding record: rule, file, line, severity, and whether it is automated (`[A]`) or needs manual confirmation (`[M]`). Cross-check `[M]` findings by reading the code; a heuristic hit is not a verdict.

### 5. Plan

Order the work:

1. High-severity security (`SEC001`-`SEC005`, `SEC009`, `SEC010`, `SEC012`, `SEC020`, `SEC026`, `SEC028`) before the Folia flag.
2. Folia blockers: `FOLIA002`-`FOLIA008`, `FOLIA010`-`FOLIA014`.
3. Structure: `ARCH` findings that would make conversion messy.
4. Performance and stability: `PERF`, `STAB`.
5. GUI and color rewrites.
6. `FOLIA001` (`folia-supported: true`) last, only when all high Folia findings are resolved or knowingly accepted.

### 6. Convert and fix

Convert to Paper APIs where the connected server is Paper or Folia, keeping a Spigot/Paper code path through a `SchedulerFacade`. Builds target the Paper API version found in the build file. Every scheduler lookup and call stays inside the single facade class (`FOLIA007`). Suggested regex transforms (not behaviour-preserving; review before applying):

- `teleport(...)` -> `teleportAsync(...)`
- `ChatColor` -> MiniMessage skeleton
- `getChunkAt(...)` -> `getChunkAtAsync(...)`

`python scripts/analyze.py <dir> --fix` prints a diff; `--fix --apply --unsafe-regex` writes after review. Anything else is done by hand.

### 7. Harden

Walk `SEC001`-`SEC030`. Every command has a permission node in the descriptor and an enforcement check in code. No concatenated SQL/shell/URL, no unsafe deserialization, no weak random for tokens, no plaintext passwords, TLS verification on. Purge secrets from source and history.

### 8. Optimize

Measure first. Capture Spark profiles before and after, record the numbers in a `spark-measured:` comment next to the changed method, and keep the change only when the numbers improve. Never add `PERF020`-style claims without evidence.

### 9. Structure

Split god classes by feature, keep `onEnable` to wiring, inject dependencies, register and unregister listeners symmetrically, declare `api-version` and `main`. Prefer package-by-feature.

### 10. GUI and color

Inventory menus use a dedicated `InventoryHolder`, cancel clicks on owned slots, check `getClickedInventory()`, clamp pagination, guard shift-click and drag, open on the player's owning thread. Text uses Adventure Components or MiniMessage, never `§` or `ChatColor`, and never parses untrusted input as MiniMessage.

### 11. Verify

- `python -m pytest -q` for the skill's own suite
- Maven/Gradle build of the plugin
- Run the analyzer again: no new high findings
- Pinned JUnit/MockBukkit tests where the project has them; MockBukkit is not Folia, so runtime Folia claims need a live Folia server checklist

### 12. Report

Report findings with rule, file, line, fix, and what was left unchanged. State what was verified by tests and what was not. Never claim runtime safety from static tests.

### 13. Optional: fork or bytecode

Fork: use GitFile's `update-upstream.yml` workflow (pinned commit `c41c7726ceada3dba2f9165aba6efe1211d7cd63`) or `scripts/fork.py`; keep attribution and license. Bytecode: `scripts/pasta.py` runs an externally supplied `Folia-Phantom-CLI` JAR against source-less plugins only; `--download URL` requires `--sha256 HASH` (HTTPS, github.com / *.githubusercontent.com allowlist, 100 MB cap, hash verified before execution). Check the upstream release before pinning a version.

## Analyzer

```bash
python scripts/analyze.py <plugin-dir>                  # markdown report
python scripts/analyze.py <plugin-dir> --json           # JSON only
python scripts/analyze.py <plugin-dir> --summary        # counts per rule
python scripts/analyze.py <plugin-dir> --markdown       # explicit markdown
python scripts/analyze.py <plugin-dir> --category FOLIA
python scripts/analyze.py <plugin-dir> --severity high
python scripts/analyze.py <plugin-dir> --fix            # print diff
python scripts/analyze.py <plugin-dir> --fix --apply --unsafe-regex  # write after review
```

Every finding carries `rule`, `severity`, `file`, `line`, `snippet`, `message`, `fix`, and `automated`. Exit codes: 0 clean, 1 findings, 2 analyzer error. The report header says it is heuristic.

## Rulebook

131 static rules across seven families. `[A]` means the analyzer detects and reports it automatically; `[M]` means manual review or an expensive signal is required.

### Folia (14 rules)

<!-- RULEBOOK:FOLIA:START -->
| ID | severity | title | detection/fix summary | [A]/[M] |
|---|---|---|---|---|
| FOLIA001 | high | folia-supported flag in descriptor | Add `folia-supported: true` to plugin.yml or paper-plugin.yml only after the other Folia findings are fixed. | [A] |
| FOLIA002 | high | No legacy Bukkit scheduler outside the fallback | Route scheduling through one SchedulerFacade; keep the legacy scheduler only in the non-Folia branch. | [A] |
| FOLIA003 | high | No synchronous teleport | Replace teleport() with teleportAsync() and handle the completion without blocking. | [A] |
| FOLIA004 | medium | Region scheduler delay and period are at least 1 tick | Use a delay and period of at least 1 tick; zero throws or is clamped depending on the API. | [A] |
| FOLIA005 | high | No shared mutable static state | Remove static mutable state or use ConcurrentHashMap, CopyOnWriteArrayList, or Atomic types. | [A] |
| FOLIA006 | high | Runtime Folia detection with plain-Bukkit fallback | Detect Folia with Class.forName("io.papermc.paper.threadedregions.RegionizedServer") or ServerBuildInfo and keep a plain-Bukkit fallback. | [A] |
| FOLIA007 | medium | Single scheduling facade | Keep every scheduler lookup and call inside one SchedulerFacade class. | [A] |
| FOLIA008 | high | NMS, packet and reflection access is isolated and reviewed | Replace NMS/craftbukkit access with a Paper API; if impossible, isolate it in one reviewed adapter on the owning thread. | [A] |
| FOLIA009 | medium | Measure hot events with Spark before changing them | Capture a Spark profile before changing PlayerMoveEvent/BlockPhysicsEvent and record the evidence with `spark-measured:`. | [A] |
| FOLIA010 | high | Entity-scheduled tasks check isValid and use the retired callback | Check entity.isValid() before and inside the task and pass the retired callback. | [A] |
| FOLIA011 | high | Never use the region scheduler for entity work | Use entity.getScheduler() for entity-owned work instead of the region scheduler. | [A] |
| FOLIA012 | high | Async scheduler only for I/O, never world access | Move block, entity, and world mutation off the async scheduler and onto the owning region or entity scheduler. | [A] |
| FOLIA013 | high | Do not use Bukkit.isPrimaryThread as a Folia safety guard | Use ownership-aware scheduling through the entity or region scheduler, not isPrimaryThread(). | [A] |
| FOLIA014 | high | Cross-region state is not shared | Confine state to the owning region or pass immutable snapshots across regions. | [M] |
<!-- RULEBOOK:FOLIA:END -->

### Architecture (16 rules)

<!-- RULEBOOK:ARCH:START -->
| ID | severity | title | detection/fix summary | [A]/[M] |
|---|---|---|---|---|
| ARCH001 | high | Valid plugin descriptor with name, version, main and api-version | Provide plugin.yml or paper-plugin.yml with name, version, main, and api-version. | [A] |
| ARCH002 | medium | paper-plugin.yml only for Paper-only plugins | Use plugin.yml for Bukkit-compatible plugins; if both descriptors exist, keep name and version aligned. | [A] |
| ARCH003 | medium | Paper API is compileOnly and not shaded | Declare the Paper API as compileOnly/provided and never bundle server classes. | [A] |
| ARCH004 | medium | Shaded external libraries are relocated | Relocate every shaded library with Shadow or the Maven Shade plugin. | [M] |
| ARCH005 | medium | Java version matches the target and is 21 or newer | Set the Maven/Gradle toolchain and release to Java 21 or newer for modern Paper. | [A] |
| ARCH006 | low | Feature-oriented package layout | Use commands/, listeners/, services/, storage/, config/, gui/, compat/, util/ or package-by-feature. | [M] |
| ARCH007 | medium | Register in onEnable and clean up in onDisable | Register listeners and commands in onEnable and unregister or cancel them in onDisable. | [A] |
| ARCH008 | low | Config as a validated POJO with defaults | Load config once into a typed record with defaults and validation; pass it around. | [M] |
| ARCH009 | medium | Commands registered in one place with declared permissions | Register every command once in onEnable and declare permissions in the descriptor. | [A] |
| ARCH010 | low | Listeners registered in one place | Keep listener registration in one visible block in onEnable. | [M] |
| ARCH011 | medium | No God class; main class only wires | Split large classes by feature; keep the main class to composition and lifecycle. | [A] |
| ARCH012 | low | Public API separated from internal implementation | Move public types into an api/ package and keep implementation packages internal. | [M] |
| ARCH013 | medium | PluginBootstrap and LifecycleEvents.COMMANDS for Paper Brigadier | Use PluginBootstrap plus LifecycleEvents.COMMANDS when using the Paper plugin loader. | [M] |
| ARCH014 | medium | getCommand result is null-checked before use | Check the PluginCommand for null and fail with a clear IllegalStateException when absent. | [A] |
| ARCH015 | medium | Bounded, named thread pools shut down on disable | Use a bounded named ExecutorService and shut it down in onDisable. | [A] |
| ARCH016 | low | README, CHANGELOG, LICENSE and versioning are present | Add README, CHANGELOG, LICENSE, and a clear versioning scheme. | [M] |
<!-- RULEBOOK:ARCH:END -->

### Performance (20 rules)

<!-- RULEBOOK:PERF:START -->
| ID | severity | title | detection/fix summary | [A]/[M] |
|---|---|---|---|---|
| PERF001 | high | No static Player, Entity, World or Chunk references | Store UUIDs or primitives, resolve the entity when needed, and invalidate on quit. | [A] |
| PERF002 | high | No synchronous chunk loads on the tick thread | Use world.getChunkAtAsync(x, z, true) and continue in the callback. | [A] |
| PERF003 | high | No blocking file, DB or HTTP work on the tick thread | Move file/DB/HTTP work to an async scheduler and return to the region thread for world changes. | [A] |
| PERF004 | medium | Hot events return early before expensive work | Check the cheap condition first and return immediately when nothing changed. | [M] |
| PERF005 | medium | Use ignoreCancelled = true where appropriate | Add ignoreCancelled = true to handlers that must not process cancelled events. | [A] |
| PERF006 | medium | MONITOR never modifies the event | Move event mutation to HIGHEST and keep MONITOR read-only. | [A] |
| PERF007 | low | Cache NamespacedKey as static final | Extract NamespacedKey constants as private static final fields. | [M] |
| PERF008 | medium | Avoid allocating in hot loops | Precompute or cache values and use StringBuilder outside the loop. | [A] |
| PERF009 | medium | Bounded thread pools and queues | Use a bounded executor and queue with an explicit rejection policy. | [A] |
| PERF010 | high | HikariCP for DB; no per-query connection | Use a shared HikariDataSource with a bounded pool and close it on disable. | [A] |
| PERF011 | high | Spark/MSPT baseline before and after | Capture and record Spark/MSPT numbers before and after each optimization. | [M] |
| PERF012 | medium | Avoid huge getNearbyEntities radius | Cap the radius, filter with an AABB, and page large result sets. | [A] |
| PERF013 | medium | Avoid Bukkit.getPlayer in loops | Index players by UUID or snapshot the lookup outside the loop. | [A] |
| PERF014 | medium | Use PDC, not lore or name, for data | Store identity in the PersistentDataContainer with a NamespacedKey. | [A] |
| PERF015 | low | Prefer PreCreatureSpawnEvent where available | Cancel expensive spawns early with PreCreatureSpawnEvent. | [M] |
| PERF016 | medium | Avoid MiniMessage.deserialize in hot paths; cache Components | Cache parsed Components and never deserialize the same static text per tick or per event. | [A] |
| PERF017 | high | getBlockAt only on the owning region thread | Hop to the region or entity scheduler before touching blocks. | [A] |
| PERF018 | medium | GUI click handler checks the holder before heavy work | Return immediately unless event.getInventory().getHolder() is your menu holder. | [A] |
| PERF019 | medium | Avoid event storms; batch or debounce | Debounce or batch frequent events and coalesce repeated state updates. | [M] |
| PERF020 | high | No Thread.sleep on the tick thread | Replace Thread.sleep with a scheduler task or move the work off the tick thread. | [A] |
<!-- RULEBOOK:PERF:END -->

### Gui (19 rules)

<!-- RULEBOOK:GUI:START -->
| ID | severity | title | detection/fix summary | [A]/[M] |
|---|---|---|---|---|
| GUI001 | high | Use a custom InventoryHolder; never compare title strings | Give every menu a dedicated InventoryHolder and compare the holder, not the title. | [A] |
| GUI002 | high | Always cancel InventoryClickEvent in custom menus | Call event.setCancelled(true) before acting on a click in your menu. | [A] |
| GUI003 | high | Always cancel InventoryDragEvent in custom menus | Call event.setCancelled(true) in every InventoryDragEvent handler for your menu. | [A] |
| GUI004 | high | Process only clicks in the top inventory | Return unless event.getClickedInventory() == event.getInventory(). | [A] |
| GUI005 | high | Tag buttons with PDC action keys; no hardcoded slot actions | Store a PDC action key on every button and dispatch on that key, not on a slot number. | [A] |
| GUI006 | low | Cache NamespacedKey as static final | Extract every NamespacedKey into a private static final field. | [A] |
| GUI007 | medium | Debounce fast clicks (150-200 ms) | Track the last click per player and ignore clicks within 150-200 ms. | [A] |
| GUI008 | medium | Handle shift-click, number keys, double-click, drop and cursor | Cancel or route shift-clicks, number keys, double-clicks, drops, and cursor actions explicitly. | [A] |
| GUI009 | low | Clean up on InventoryCloseEvent and PlayerQuitEvent | Remove per-viewer menu state on close and on quit. | [M] |
| GUI010 | low | Pagination for large menus | Render only the visible page and serialize the page index in the holder. | [M] |
| GUI011 | medium | Async data loads show a placeholder then update on the region thread | Render a placeholder, load asynchronously, then update the inventory on the player's region thread. | [M] |
| GUI012 | high | No item duplication: atomic transaction, re-check inventory | Re-check the item and inventory atomically before removing or adding items; debounce the click. | [A] |
| GUI013 | medium | PDC tamper check for custom items | Store an identifier plus a signature or hash in the PDC and verify both before trusting an item. | [M] |
| GUI014 | high | Open inventory only on the entity or region thread | Never call openInventory from an async continuation; schedule it on the player's entity or region scheduler. | [A] |
| GUI015 | medium | Use Adventure Component titles | Call Bukkit.createInventory(holder, size, Component.text(...)) with an Adventure Component title. | [A] |
| GUI016 | low | InvUI or Menu Type API is an optional documented choice | Document whether you use InvUI, the Menu Type API, or the Paper inventory API. | [M] |
| GUI017 | medium | No reliance on item display name or lore for identity | Identify items through PDC keys, never by comparing display name or lore. | [A] |
| GUI018 | low | Cursor safety: return or clear the cursor on close | Return or clear the cursor item when the menu closes so it cannot be lost. | [M] |
| GUI019 | high | Pagination without bounds check | Clamp page index between 0 and pageCount - 1 before indexing. | [A] |
<!-- RULEBOOK:GUI:END -->

### Color (14 rules)

<!-- RULEBOOK:COLOR:START -->
| ID | severity | title | detection/fix summary | [A]/[M] |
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

### Security (30 rules)

<!-- RULEBOOK:SEC:START -->
| ID | severity | title | detection/fix summary | [A]/[M] |
|---|---|---|---|---|
| SEC001 | critical | Permission check on every command root and subcommand | Declare and check sender.hasPermission(...) before any command work. | [A] |
| SEC002 | medium | Console and non-player handling is explicit | Use sender instanceof Player before casting; handle console explicitly. | [A] |
| SEC003 | high | Least-privilege default permissions | Use default: false or op only where appropriate; never default: op for player commands. | [A] |
| SEC004 | critical | No setOp(true) from command paths | Remove op escalation from commands and use a dedicated permission node. | [A] |
| SEC005 | high | No dispatchCommand with unvalidated user input | Allowlist the command and arguments before dispatchCommand. | [A] |
| SEC006 | critical | No Runtime.exec or ProcessBuilder with user input | Remove OS command execution from player input; use fixed argument lists and allowlisted operations only. | [A] |
| SEC007 | high | No Class.forName, setAccessible, Unsafe or MethodHandles without review | Isolate and document reflection; never use it on player-controlled names. | [A] |
| SEC008 | critical | No ObjectInputStream, unsafe YAML, ScriptEngine or URLClassLoader | Use a typed, validated parser; enable SafeConstructor when loading YAML. | [A] |
| SEC009 | critical | SQL uses PreparedStatement placeholders only | Replace concatenated SQL with PreparedStatement placeholders and bound parameters. | [A] |
| SEC010 | high | DB resources closed with try-with-resources | Open Connection, Statement, and ResultSet in try-with-resources. | [A] |
| SEC011 | high | Numeric validation: isFinite, bounds, overflow, cents or BigDecimal | Reject non-finite, out-of-range, or overflowing numbers and use BigDecimal or integer cents for money. | [A] |
| SEC012 | medium | UUID parsing validated | Wrap UUID.fromString in try/catch for IllegalArgumentException. | [A] |
| SEC013 | critical | Path traversal: canonicalize and stay under root | Resolve against a fixed root, call normalize/toRealPath, and require startsWith(root). | [A] |
| SEC014 | critical | Zip slip and zip bomb protections | Validate every entry name stays under the destination and cap entry count and total size. | [A] |
| SEC015 | high | SSRF: HTTPS allowlist, timeout, no redirects, private IP block | Allowlist HTTPS hosts, block private/link-local addresses, disable redirects, and set timeouts. | [A] |
| SEC016 | high | MiniMessage injection: use Placeholder.unparsed and strip click/hover/insertion | Use Placeholder.unparsed for player text and strip click/hover/insertion tags. | [A] |
| SEC017 | medium | PDC tamper check: identifier plus signature, not lore | Store an identifier and an HMAC signature in the PDC and verify both before trusting an item. | [A] |
| SEC018 | high | Item dupe race: entity-thread inventory, debounce, atomic re-check | Mutate inventories on the owning thread, debounce clicks, and re-check the item atomically before remove/add. | [A] |
| SEC019 | high | Book, sign, tab-complete and packet DoS caps and rate limits | Cap page length, entry count, packet rate, and tab-complete results; add a per-player rate limit. | [A] |
| SEC020 | medium | Rate-limit commands and webhooks | Add a token bucket or cooldown per sender for expensive commands and webhooks. | [A] |
| SEC021 | critical | No hardcoded secrets; no secrets in logs | Remove the value, rotate it, and load configuration from a non-committed source. | [A] |
| SEC022 | medium | Webhook URL validation and rate limit | Validate the webhook host over HTTPS and rate-limit outbound calls. | [A] |
| SEC023 | medium | Update checker is opt-in; no surprise outbound calls | Make update checks opt-in and document every outbound request. | [A] |
| SEC024 | high | No logging of passwords, tokens or session data | Redact credentials and session data before logging. | [A] |
| SEC025 | medium | Config injection: validate keys, no arbitrary class instantiation | Map allowed config names to classes explicitly; never instantiate a class named by config. | [A] |
| SEC026 | medium | Placeholder injection: do not parse third-party placeholders into trusted components | Insert third-party placeholder output with Placeholder.unparsed or sanitize it first. | [A] |
| SEC027 | medium | Command suggestion injection: validate tab-complete input | Validate and allowlist tab-complete input before using it. | [A] |
| SEC028 | high | World and block protections: no unauthorized block or entity mutation | Check region ownership and permission before mutating blocks or entities. | [M] |
| SEC029 | high | PlayerCommandPreprocessEvent handlers must not trust the raw string | Parse the raw command safely and allowlist what you dispatch or execute. | [A] |
| SEC030 | medium | Permission wildcard * must not be assumed | Check explicit permission nodes instead of hasPermission("*"). | [A] |
<!-- RULEBOOK:SEC:END -->

### Stability (18 rules)

<!-- RULEBOOK:STAB:START -->
| ID | severity | title | detection/fix summary | [A]/[M] |
|---|---|---|---|---|
| STAB001 | high | onDisable flushes DB, closes pools and cancels tasks | Flush pending writes, close database pools, and cancel owned tasks in onDisable. | [A] |
| STAB002 | medium | Lifecycle wrapped with meaningful error logging | Wrap lifecycle code with contextual logging and disable the plugin on fatal failure. | [M] |
| STAB003 | high | Config validation with defaults and clear errors | Read config with defaults, validate ranges and types, and throw a clear error when invalid. | [A] |
| STAB004 | medium | /reload is safe or explicitly unsupported | Either support /reload fully or reject it and tell users to restart. | [A] |
| STAB005 | medium | DB schema version and migrations | Version the schema and apply ordered migrations at startup. | [A] |
| STAB006 | high | Transactions and idempotency for economy and inventory data | Use a transaction and idempotency key for every economy or inventory update. | [M] |
| STAB007 | medium | Timeouts and retries on network/DB | Set connect and read timeouts and add a bounded retry policy. | [A] |
| STAB008 | medium | Bounded queues with a rejection policy | Use a bounded queue and define what happens when it is full. | [M] |
| STAB009 | medium | Graceful degradation when a dependency is missing | Check soft dependencies and disable only the affected feature when missing. | [M] |
| STAB010 | low | Feature flags and config toggles | Put optional features behind config toggles with safe defaults. | [M] |
| STAB011 | low | Diagnostics: /plugin status and health check | Add a status/health command showing DB, tasks, and dependency state. | [M] |
| STAB012 | high | No silent catch (Exception e) {} | Log the exception with context and handle or rethrow; never swallow it silently. | [A] |
| STAB013 | critical | No System.exit in plugin code | Never exit the JVM from a plugin; disable the plugin and log the failure. | [A] |
| STAB014 | medium | Clear IllegalStateException messages with plugin name | Include the plugin name and the failed operation in every IllegalStateException message. | [A] |
| STAB015 | medium | PlayerQuitEvent cleanup of per-player state | Remove per-player state in PlayerQuitEvent. | [M] |
| STAB016 | medium | Chunk and entity unload cleanup where applicable | Remove map entries when chunks or entities unload. | [M] |
| STAB017 | high | Data backup before destructive migration | Back up data before a destructive schema or config migration. | [M] |
| STAB018 | low | Version compatibility check at startup | Check server and plugin version compatibility at startup and warn clearly. | [M] |
<!-- RULEBOOK:STAB:END -->

## References

- `references/migration-patterns.md` — Folia scheduler facade, teleport, chunk, entity-validity patterns
- `references/security-checklist.md` — SEC001-SEC030 with tests and manual checks
- `references/architecture-patterns.md` — ARCH001-ARCH016
- `references/performance-playbook.md` — PERF001-PERF020 and Spark workflow
- `references/gui-patterns.md` — GUI001-GUI019
- `references/color-and-text.md` — COLOR001-COLOR014 and MiniMessage migration
- `references/stability-checklist.md` — STAB001-STAB018
- `references/testing-playbook.md` — JUnit/MockBukkit limits, live Folia checklist
- `references/source-notes.md` — fetched sources, failed fetches, verification status

## Honesty

- The analyzer is heuristic. A clean run is not a security audit or proof of thread safety.
- MockBukkit is not Folia; tests passing under MockBukkit prove nothing about Folia region scheduling.
- `pasta` cannot check `SEC001`-`SEC030`; bytecode output is reviewed by hand.
- Folia runtime safety requires a live Folia server and the manual checklist in the migration references.
- Any item marked `UNVERIFIED:` in references has not been fetched or executed and must not be quoted as fact.

## Fork and bytecode detail

Fork workflow (GitFile): requires `gh auth status` logged in, confirm with the owner before creating a fork or pushing, then `python scripts/fork.py --repo-dir . --upstream OWNER/REPO --yes`. The script requires a clean checkout, creates or verifies the fork, configures `origin`/`upstream`, writes `gitfile.json`, `upstream.ref`, `patches/`, `.gitignore`, the `update-upstream.yml` caller workflow, and `CREDITS.md`. It never force-pushes and never rewrites upstream history. `scripts/rewrite_links.py . --upstream OWNER/REPO --target YOUR/REPO` previews link rewrites; `--apply` writes them.

Bytecode lane (pasta): source conversion is the default. For a source-less plugin or an explicit request, `python scripts/pasta.py --jar path/to/Plugin.jar --pasta-jar path/to/Folia-Phantom-CLI-2.0.0.jar`. This repository does not vendor pasta (MIT, Copyright (c) 2026 MARVserver); invoke it externally and keep attribution. `--download URL` requires `--sha256 HASH`, allows only HTTPS github.com / *.githubusercontent.com URLs up to 100 MB, and verifies the hash before executing; `--pasta-ref` is a `scripts/fork.py` flag. Bytecode patching cannot check `SEC001`-`SEC030`; review the output by hand.

## Sources

- PaperMC scheduler docs: https://docs.papermc.io/paper/dev/scheduler/
- PaperMC Folia support docs: https://docs.papermc.io/paper/dev/folia-support/
- PaperMC entity teleport docs: https://docs.papermc.io/paper/dev/entity-teleport/
- Folia overview: https://docs.papermc.io/folia/reference/overview/
- Folia region logic: https://docs.papermc.io/folia/reference/region-logic/
- PaperMC Folia FAQ: https://docs.papermc.io/folia/faq/
- ProjectUnified/MineLib: https://github.com/ProjectUnified/MineLib
- ProjectUnified/GitFile: https://github.com/ProjectUnified/GitFile
- CraftCanvasMC/Canvas: https://github.com/CraftCanvasMC/Canvas
- sickn33/agentic-awesome-skills minecraft-bukkit-pro: https://github.com/sickn33/agentic-awesome-skills/blob/main/skills/minecraft-bukkit-pro/SKILL.md
- Anthropic security-guidance: https://github.com/anthropics/claude-plugins-official/tree/main/plugins/security-guidance and https://code.claude.com/docs/en/security-guidance
- Anthropic code-review: https://github.com/anthropics/claude-plugins-official/tree/main/plugins/code-review and https://code.claude.com/docs/en/code-review
- Anthropic feature-dev: https://github.com/anthropics/claude-plugins-official/tree/main/plugins/feature-dev
- superpowers: https://github.com/obra/superpowers
- context7: https://github.com/upstash/context7
- pasta (MIT, Copyright (c) 2026 MARVserver): https://github.com/Summer110622/pasta and https://github.com/Summer110622/pasta/blob/develop/LICENSE
- Claude Code plugin reference: https://code.claude.com/docs/en/plugins-reference
- OpenCode config reference: https://opencode.ai/docs/config/

See `references/source-notes.md` and `README.md` for fetched quotes, failed fetches, and `UNVERIFIED:` items.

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

Convert to Paper APIs where the connected server is Paper or Folia, keeping a Spigot/Paper code path through a `SchedulerFacade`. Builds target the Paper API version found in the build file. Every scheduler lookup and call stays inside the single facade class (`FOLIA007`). Safe automated fixes are limited to three transforms:

- `teleport(...)` -> `teleportAsync(...)`
- `ChatColor` -> MiniMessage skeleton
- `getChunkAt(...)` -> `getChunkAtAsync(...)`

`python scripts/analyze.py <dir> --fix` prints a diff; add `--apply` to write. Anything else is done by hand.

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

Fork: use GitFile's `update-upstream.yml` workflow (pinned commit `c41c7726ceada3dba2f9165aba6efe1211d7cd63`) or `scripts/fork.py`; keep attribution and license. Bytecode: `scripts/pasta.py` fetches and runs `Folia-Phantom-CLI` against source-less plugins only; check upstream release before pinning a version.

## Analyzer

```bash
python scripts/analyze.py <plugin-dir>                  # markdown report
python scripts/analyze.py <plugin-dir> --json           # JSON only
python scripts/analyze.py <plugin-dir> --summary        # counts per rule
python scripts/analyze.py <plugin-dir> --markdown       # explicit markdown
python scripts/analyze.py <plugin-dir> --category FOLIA
python scripts/analyze.py <plugin-dir> --severity high
python scripts/analyze.py <plugin-dir> --fix            # print diff
python scripts/analyze.py <plugin-dir> --fix --apply    # write safe fixes
```

Every finding carries `rule`, `severity`, `file`, `line`, `snippet`, `message`, `fix`, and `automated`. Exit codes: 0 clean, 1 findings, 2 analyzer error. The report header says it is heuristic.

## Rulebook

131 static rules across seven families. `[A]` means the analyzer detects and reports it automatically; `[M]` means manual review or an expensive signal is required.

### Folia (14 rules)

| Rule | Sev | Detects | Fix | Flag |
|---|---|---|---|---|
| FOLIA001 | high | Missing folia-supported flag | Add `folia-supported: true` to plugin.yml (or paper-plugin.yml) only after the other Folia findings are fixed. | [A] |
| FOLIA002 | high | Legacy Bukkit scheduler used outside fallback | Route scheduling through SchedulerFacade: Folia schedulers when detected, legacy scheduler only in the Paper/Spigot fallback branch. | [A] |
| FOLIA003 | high | Synchronous teleport | Use teleportAsync() and handle completion without blocking the owning thread. | [A] |
| FOLIA004 | medium | Zero scheduler delay/period | Use at least 1 tick for delayed/repeating scheduler work; 0 throws or is clamped depending on the API. | [A] |
| FOLIA005 | high | Shared mutable static state | Move state behind ConcurrentHashMap/atomic structures or confine it to the owning region/entity task. | [A] |
| FOLIA006 | high | Folia APIs without runtime platform detection | Detect Folia at runtime with Class.forName("io.papermc.paper.threadedregions.RegionizedServer") or the official ServerBuildInfo check, and keep a Spigot/Paper fallback. | [A] |
| FOLIA007 | medium | Scheduler access outside single SchedulerFacade | Keep every scheduler lookup and call inside one SchedulerFacade class; callers use ordinary methods. | [A] |
| FOLIA008 | high | NMS or packet-level access | Replace NMS/craftbukkit access with a Paper API or run it on the owning region thread after review; flag for manual porting. | [A] |
| FOLIA009 | medium | Hot event handler lacks Spark measurement marker | Capture a Spark profile before changing PlayerMoveEvent/BlockPhysicsEvent logic; record evidence with a `spark-measured:` comment. | [A] |
| FOLIA010 | high | Entity scheduler without validity/retired-callback handling | Use the retired callback/isValid() checks for entity-owned work and drop tasks for removed entities. | [A] |
| FOLIA011 | high | Synchronous chunk access | Use getChunkAtAsync()/getChunkAtAsyncUrgently() and continue work in the completion callback. | [A] |
| FOLIA012 | high | World or block mutation from an async context | Mutate blocks/world state on the owning region thread, never inside runTaskAsynchronously or the async scheduler. | [A] |
| FOLIA013 | high | Cross-region entity access | Touch an entity only from its owning region/entity scheduler; hop through the entity scheduler when ownership may differ. | [A] |
| FOLIA014 | medium | Player lookup from async or global task | Resolve players on the owning thread, or pass UUIDs and re-resolve inside the region/entity task. | [A] |

### Architecture (16 rules)

| Rule | Sev | Detects | Fix | Flag |
|---|---|---|---|---|
| ARCH001 | medium | God class over 800 lines | Split by feature: listener, command, service, repository. One reason to change per class. | [M] |
| ARCH002 | high | onEnable performs heavy work | Keep onEnable to wiring: register listeners/commands, load typed config, schedule deferred startup work. | [A] |
| ARCH003 | medium | Static singleton accessor | Inject the plugin instance through constructors; keep one composition root in onEnable. | [A] |
| ARCH004 | medium | Service locator inside business logic | Pass collaborators in through constructors instead of calling Bukkit.getPluginManager() deep in logic. | [A] |
| ARCH005 | medium | Listener registered but never unregistered | Unregister with HandlerList.unregisterAll(this) in onDisable, or rely on plugin-scoped registration only. | [A] |
| ARCH006 | low | Dependency constructed inline instead of injected | Construct once in the composition root and pass it in; inline construction hides lifecycle and makes tests brittle. | [A] |
| ARCH007 | low | Package-by-layer instead of package-by-feature | Group by feature (home/, kit/, gui/) with internal layering; keeps changes local. | [M] |
| ARCH008 | medium | Command logic inside an event listener | Move command handling into a command class and share a service with the listener. | [A] |
| ARCH009 | low | Config key read inline | Load config once into a typed record with defaults and validation; pass the record around. | [A] |
| ARCH010 | low | Hardcoded user-facing message | Move messages to config or a message service so servers can translate and restyle them. | [M] |
| ARCH011 | high | Missing api-version in descriptor | Declare api-version matching the compiled Paper API (for example '1.21') in plugin.yml. | [A] |
| ARCH012 | high | Missing main class in descriptor | Declare `main:` with the fully qualified JavaPlugin subclass. | [A] |
| ARCH013 | medium | Duplicate command registration | Register each command once in onEnable and keep the descriptor in sync. | [A] |
| ARCH014 | medium | Cancellable event handler without ignoreCancelled | Add @EventHandler(ignoreCancelled = true) when cancelled events must not re-trigger your logic. | [A] |
| ARCH015 | high | Blocking I/O inside an event handler | Move file/database/network work to the async scheduler and return to the region thread for world changes. | [A] |
| ARCH016 | medium | Owned resource without onDisable teardown | Close pools, cancel tasks, unregister listeners and flush state in onDisable. | [A] |

### Performance (20 rules)

| Rule | Sev | Detects | Fix | Flag |
|---|---|---|---|---|
| PERF001 | high | Unbounded getNearbyEntities radius | Clamp the radius, filter by AABB, and page large result sets. | [A] |
| PERF002 | high | Chunk load per tick | Load chunks asynchronously once and cache the result; never force-load in a repeating task. | [A] |
| PERF003 | medium | Online player scan inside a loop | Snapshot Bukkit.getOnlinePlayers() once outside the loop, or index players by UUID. | [A] |
| PERF004 | low | String concatenation in a loop | Use StringBuilder or String.join for repeated concatenation. | [A] |
| PERF005 | low | ItemStack clone in a hot loop | Clone once and reuse, or build the item lazily per viewer. | [A] |
| PERF006 | medium | One-tick repeating task for non-critical work | Use the longest acceptable period; 1-tick timers dominate tick time on busy servers. | [A] |
| PERF007 | low | Repeated getLocation allocation | Read location once per handler and reuse the immutable copy. | [A] |
| PERF008 | medium | Block state read in a loop | Cache block data or use a snapshot/AsyncChunk load for bulk reads. | [A] |
| PERF009 | low | Stream allocation in a hot path | Use a plain loop in per-tick or per-event code; streams allocate heavily. | [A] |
| PERF010 | low | UUID.randomUUID in a hot path | Generate IDs once at creation time, not per call. | [A] |
| PERF011 | low | String.format in a hot path | Prefer concatenation or a cached formatter outside the hot loop. | [A] |
| PERF012 | high | Synchronous database query on the main thread | Run JDBC on the async scheduler and hand results back to the region thread. | [A] |
| PERF013 | medium | Unbounded in-memory cache | Use a size-bounded cache with expiry (Caffeine or a capped LinkedHashMap). | [A] |
| PERF014 | medium | Inventory fill without pagination | Page large inventories and render only the visible window. | [A] |
| PERF015 | low | PersistentDataContainer re-read per access | Read the container once per operation and cache derived values. | [A] |
| PERF016 | low | Repeated getConfig() calls | Cache the FileConfiguration reference or a typed snapshot. | [A] |
| PERF017 | low | Reflection over event handlers | Use the event API directly; reflection breaks under module boundaries and costs startup time. | [A] |
| PERF018 | medium | Chunk entity scan without AABB | Use getNearbyEntities with a tight bounding box instead of scanning a whole chunk. | [A] |
| PERF019 | low | Broadcast inside a loop | Broadcast once, or send to the specific audience. | [A] |
| PERF020 | medium | Optimization without Spark evidence | Capture a Spark profile before and after; record the numbers in a `spark-measured:` comment. | [A] |

### Gui (19 rules)

| Rule | Sev | Detects | Fix | Flag |
|---|---|---|---|---|
| GUI001 | low | Inventory created without a title | Pass an explicit Component title so players and logs can identify the menu. | [A] |
| GUI002 | high | createInventory with null holder | Pass a dedicated InventoryHolder so clicks can be attributed to your menu, not guessed from the title. | [A] |
| GUI003 | high | Click handler does not cancel the event | Call event.setCancelled(true) for every slot your menu owns. | [A] |
| GUI004 | high | Click handler does not check the clicked inventory | Compare event.getClickedInventory() with the menu inventory before acting; player inventory clicks must fall through. | [A] |
| GUI005 | high | GUI state in a static map | Store per-viewer state in the holder instance or a session object keyed by UUID with cleanup on close. | [A] |
| GUI006 | high | Inventory size not a multiple of 9 | Use 9, 18, 27, 36, 45 or 54 slots. | [A] |
| GUI007 | high | Slot index outside inventory bounds | Validate slot < inventory.getSize() before setItem/click handling. | [A] |
| GUI008 | medium | Shift-click path unguarded | Handle isShiftClick()/isMoveToOtherInventory explicitly or cancel the event. | [A] |
| GUI009 | medium | Drag event not cancelled | Cancel InventoryDragEvent for menu slots, or allow only known slots. | [A] |
| GUI010 | low | Menu reopened instead of updated | Update the existing inventory in place; reopening flickers and loses cursor state. | [A] |
| GUI011 | low | Display name without italic reset | Wrap names in <italic:false> or Component.text(...).decoration(ITALIC, false). | [A] |
| GUI012 | medium | Lore built with legacy color codes | Build lore with MiniMessage/Components instead of § or ChatColor. | [A] |
| GUI013 | low | closeInventory on an already-closed view | Check the viewer still has the menu open before closing. | [A] |
| GUI014 | medium | Menu identity inferred from title text | Identify menus by holder type, never by comparing titles. | [A] |
| GUI015 | low | Click cooldown missing | Debounce per player (for example 100-200 ms) to stop double-click duplication. | [A] |
| GUI016 | medium | InventoryHolder not used for identity | Implement InventoryHolder on the menu class and compare holders in the listener. | [A] |
| GUI017 | medium | Viewer collection mutated while iterating | Copy getViewers() into a new list before closing or modifying. | [A] |
| GUI018 | high | GUI opened from an async thread | Open inventories on the player's owning region/entity thread. | [A] |
| GUI019 | high | Pagination without bounds check | Clamp page to [0, pageCount-1] and handle an empty result set. | [A] |

### Color (14 rules)

| Rule | Sev | Detects | Fix | Flag |
|---|---|---|---|---|
| COLOR001 | medium | Legacy ChatColor usage | Replace ChatColor with Adventure Components or MiniMessage tags. | [A] |
| COLOR002 | medium | Section-sign color literal | Replace § codes with MiniMessage tags or Components. | [A] |
| COLOR003 | low | LegacyComponentSerializer without a migration need | Prefer native Components; deserialize legacy text only at a hard boundary. | [A] |
| COLOR004 | low | Raw JSON text component | Build Components with the Adventure API instead of hand-written JSON. | [A] |
| COLOR005 | medium | Unclosed MiniMessage tag | Close every tag or use a self-contained component; MiniMessage throws on malformed input. | [A] |
| COLOR006 | high | Untrusted input parsed as MiniMessage | Never parse player input as MiniMessage; escape it with MiniMessage.miniMessage().escapeTags(input). | [A] |
| COLOR007 | low | Ampersand color codes in config | Store MiniMessage strings and translate only at render time. | [A] |
| COLOR008 | low | Color change without reset | Close the tag or append <reset> so following text keeps the intended style. | [A] |
| COLOR009 | low | Hex color without leading # | Use <#RRGGBB> or <color:#RRGGBB>. | [A] |
| COLOR010 | medium | translateAlternateColorCodes call | Replace with MiniMessage deserialization at the boundary. | [A] |
| COLOR011 | medium | Adventure not shaded or relocated | Shade and relocate Adventure only if the target server may lack it; Paper bundles it. | [A] |
| COLOR012 | low | Component built by string concatenation | Compose with Component.text(...).append(...) to keep styles scoped. | [A] |
| COLOR013 | medium | Title/subtitle with legacy codes | Send title Components via Adventure, not legacy strings. | [A] |
| COLOR014 | low | Book pages with legacy codes | Store pages as MiniMessage strings and deserialize per render. | [A] |

### Security (30 rules)

| Rule | Sev | Detects | Fix | Flag |
|---|---|---|---|---|
| SEC001 | critical | Command handler without permission check | Check sender.hasPermission(...) before command work and declare the permission in the plugin descriptor. | [A] |
| SEC002 | critical | Unvalidated player input reaches a dangerous sink | Allowlist or strictly validate input before exec/file/command/number parsing; fail closed. | [A] |
| SEC003 | critical | Hardcoded secret or credential | Remove the value, rotate it, and load configuration from a non-committed source. | [A] |
| SEC004 | high | Possible injection through string concatenation | Use prepared statements/argument lists instead of concatenating input into SQL or shell commands. | [A] |
| SEC005 | high | Possible SSRF through user-controlled URL | Allowlist destinations, reject private/link-local addresses, and apply timeouts and response limits. | [A] |
| SEC006 | critical | Possible auth/privilege bypass | Remove op/privilege escalation from command input and gate privileged operations on explicit permissions. | [A] |
| SEC007 | high | Command declared without permission in plugin descriptor | Add a permission node to every command block in plugin.yml/paper-plugin.yml and enforce it in code. | [A] |
| SEC008 | high | Permission declared but never enforced | Call hasPermission at the entry point of the command or service, not only in the descriptor. | [A] |
| SEC009 | critical | setOp from command input | Never grant op from a command path; use a dedicated permission and an audited admin flow. | [A] |
| SEC010 | critical | Path traversal in file handling | Resolve against a fixed root, normalize, and reject paths that escape it. | [A] |
| SEC011 | critical | Zip slip during archive extraction | Validate every entry name stays under the destination directory before writing. | [A] |
| SEC012 | critical | Deserialization of untrusted data | Never deserialize untrusted bytes; use a typed, validated format such as JSON with a schema. | [A] |
| SEC013 | medium | Weak random for tokens | Use SecureRandom (or UUID.randomUUID) for anything security-relevant. | [A] |
| SEC014 | high | Hardcoded admin identity bypass | Use permission nodes, not embedded names or UUIDs, for privileged access. | [A] |
| SEC015 | medium | Command without rate limiting | Debounce expensive commands per sender and log repeated attempts. | [A] |
| SEC016 | low | Log injection through unsanitized input | Strip newlines/control characters before logging player-supplied text. | [A] |
| SEC017 | medium | SQL LIKE wildcard injection | Escape %, _ and the escape character in user input used with LIKE. | [A] |
| SEC018 | high | Reflection on an untrusted class name | Map allowed names to classes explicitly; never Class.forName user input. | [A] |
| SEC019 | critical | ScriptEngine evaluation of input | Remove script evaluation; use a typed parser or a fixed command table. | [A] |
| SEC020 | critical | ProcessBuilder with player input | Never build OS commands from player input; use fixed argument lists and allowlisted operations. | [A] |
| SEC021 | high | Unsafe YAML deserialization | Load YAML with a safe constructor and validate the resulting types. | [A] |
| SEC022 | medium | Tab completer without permission filter | Filter completions by permission so hidden commands are not disclosed. | [A] |
| SEC023 | medium | Negation-only permission check | Require an explicit positive permission; `!node` alone is not authorization. | [A] |
| SEC024 | high | Player name used as identity | Key identity on UUID; names change and are spoofable in some proxies. | [A] |
| SEC025 | medium | Trusting X-Forwarded-For without a trusted proxy | Only honor forwarding headers from known proxies; otherwise use the socket address. | [A] |
| SEC026 | critical | TLS verification disabled | Remove trust-all managers and hostname verifiers; fix the certificate chain instead. | [A] |
| SEC027 | high | MD5/SHA-1 used for passwords | Use a password KDF (bcrypt, scrypt, Argon2) with per-user salt. | [A] |
| SEC028 | critical | Plaintext password storage | Store only a salted KDF hash; never log or persist the plaintext. | [A] |
| SEC029 | medium | Non-cryptographic nonce | Use SecureRandom for nonces, salts and session identifiers. | [A] |
| SEC030 | high | Clipboard/schematic load from untrusted input | Resolve schematics from a fixed allowlisted directory and validate the file type. | [A] |

### Stability (18 rules)

| Rule | Sev | Detects | Fix | Flag |
|---|---|---|---|---|
| STAB001 | high | Empty catch block | Log the exception with context and handle or rethrow; never swallow it silently. | [A] |
| STAB002 | medium | Catching Throwable | Catch the specific exceptions you can handle; let Errors propagate. | [A] |
| STAB003 | critical | System.exit in plugin code | Never exit the JVM from a plugin; disable the plugin or report the failure. | [A] |
| STAB004 | high | Thread.sleep on the main thread | Use the scheduler; blocking the main thread stalls the whole server. | [A] |
| STAB005 | high | Unbounded while(true) loop | Add a termination condition, a budget, or move the loop to an async task with cancellation. | [A] |
| STAB006 | medium | Missing null check after player lookup | getPlayer/getPlayerExact return null when offline; guard before use. | [A] |
| STAB007 | low | Config read without a default | Pass an explicit default and validate the type. | [A] |
| STAB008 | high | JDBC resource not closed | Use try-with-resources for Connection/Statement/ResultSet. | [A] |
| STAB009 | medium | Stream not closed | Use try-with-resources for every InputStream/OutputStream. | [A] |
| STAB010 | medium | Descriptor version mismatch | Keep plugin.yml version aligned with the build version. | [A] |
| STAB011 | medium | Scheduled task not cancelled on disable | Track task handles and cancel them in onDisable. | [A] |
| STAB012 | low | Over-broad cancelTasks call | Cancel only the tasks you own; cancelTasks(plugin) is acceptable, global cancellation is not. | [A] |
| STAB013 | high | Player used after an async delay | Re-resolve the player by UUID and check isOnline() inside the task. | [A] |
| STAB014 | medium | ItemMeta null dereference | getItemMeta() may return null; guard or use the Paper API that returns a non-null meta. | [A] |
| STAB015 | medium | Null world from location | Check getWorld() != null before world operations. | [A] |
| STAB016 | medium | Unsupported plugin reload state | Do not support /reload; document a restart and rebuild state in onEnable. | [A] |
| STAB017 | low | ClassCastException risk on getPlugin | Check instanceof before casting a plugin reference. | [A] |
| STAB018 | high | Startup failure without disable | On a fatal startup error, log, disable the plugin and return instead of continuing half-initialized. | [A] |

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

Bytecode lane (pasta): source conversion is the default. For a source-less plugin or an explicit request, `python scripts/pasta.py --jar path/to/Plugin.jar --pasta-jar path/to/Folia-Phantom-CLI-2.0.0.jar`. This repository does not vendor pasta (MIT, Copyright (c) 2026 MARVserver); invoke it externally and keep attribution. `--download` fetches the pinned CLI asset; `--pasta-ref` overrides it. Bytecode patching cannot check `SEC001`-`SEC030`; review the output by hand.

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

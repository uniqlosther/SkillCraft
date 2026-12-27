#!/usr/bin/env python3
"""SkillCraft static analyzer for Bukkit/Paper/Spigot/Folia plugin folders.

Standard library only. Every finding is a heuristic that points at a source
location. Static findings are not runtime proof of Folia safety, thread
safety, or security. See references/source-notes.md for provenance.

Exit codes: 0 clean, 1 findings, 2 tool/usage error.
"""
from __future__ import annotations

import argparse
import difflib
import json
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable

FOLIA_MARKER = 'Class.forName("io.papermc.paper.threadedregions.RegionizedServer")'
FOLIA_MARKER_RE = re.compile(
    r'Class\.forName\s*\(\s*"io\.papermc\.paper\.threadedregions\.RegionizedServer"\s*\)'
)
LEGACY_SCHEDULER_RE = re.compile(
    r"(?:Bukkit\.getScheduler\s*\(|(?:getServer\(\)|\bserver)\s*\.\s*getScheduler\s*\("
    r"|new\s+BukkitRunnable\b|\.runTask(?:Later|Timer|Asynchronously)?\s*\()"
)
FOLIA_SCHEDULER_RE = re.compile(
    r"(?:getGlobalRegionScheduler|getRegionScheduler|getAsyncScheduler|getEntityScheduler)\s*\("
)
TELEPORT_RE = re.compile(r"\.teleport\s*\(")
ZERO_DELAY_RE = re.compile(
    r"(?:runTaskLater|runTaskTimer|runDelayed|runAtFixedRate|scheduleSyncDelayedTask"
    r"|scheduleSyncRepeatingTask)\s*\([^;{}]{0,500}?,\s*0L?\s*(?:,\s*0L?\s*)?\)"
)
STATIC_COLLECTION_RE = re.compile(
    r"\bstatic\b[^;=\n]*\b(?:HashMap|HashSet|ArrayList|LinkedList|WeakHashMap|TreeMap|TreeSet"
    r"|Map|List|Set|Collection|Deque|Queue)\s*(?:<[^;=\n]*>)?\s+[A-Za-z_$][\w$]*\s*(?:=|;)"
)
STATIC_MUTABLE_RE = re.compile(
    r"\bstatic\s+(?!final\b)(?:volatile\s+)?(?:[A-Za-z_$][\w$<>\[\].?,\s]*)\s+[A-Za-z_$][\w$]*\s*(?:=|;)"
)
NMS_RE = re.compile(
    r"(?:net\.minecraft|org\.bukkit\.craftbukkit|\bPacketPlayOut|\bServerPlayer\b"
    r"|\bsendPacket\s*\(|\bMinecraftServer\b|\bCraftPlayer\b)"
)
HOT_EVENT_RE = re.compile(r"\b(?:PlayerMoveEvent|BlockPhysicsEvent)\b")
ENTITY_SCHEDULER_RE = re.compile(
    r"\bEntityScheduler\b|\.getScheduler\s*\(\s*\)\s*\.\s*(?:run|runDelayed|runAtFixedRate|execute)\s*\("
)
SECRET_RE = re.compile(
    r"(?:password|passwd|secret|api[_-]?key|token)\s*[:=]\s*\"[^\"]{6,}\""
    r"|AKIA[0-9A-Z]{16}|-----BEGIN [A-Z ]*PRIVATE KEY-----",
    re.IGNORECASE,
)
SQL_CONCAT_RE = re.compile(
    r"(?:\.(?:execute|executeQuery|executeUpdate)|prepareStatement)\s*\([^;]*\+"
)
SSRF_RE = re.compile(
    r"(?:new\s+URL\s*\(|URI\.create\s*\(|HttpRequest\.newBuilder\s*\([^;]*)\s*[^;]*"
    r"(?:args\[|getMessage\s*\(|getInput\s*\(|readLine\s*\()"
)
AUTH_BYPASS_RE = re.compile(r"\.setOp\s*\(\s*true\s*\)|\bop\s*\(\s*[^)]*args\[")
VALIDATION_RE = re.compile(
    r"(?:Pattern\.(?:matches|compile)|\.matches\s*\(|isValid(?:Input|Name|Arg)\w*\s*\(|ALLOWED|allowlist|sanitize|validate|try\s*\{)"
)
COMMAND_HANDLERS = ("CommandExecutor", "TabExecutor", "onCommand(")

SEVERITY_ORDER = {"critical": 4, "high": 3, "medium": 2, "low": 1, "info": 0}
FAMILIES = ("folia", "architecture", "performance", "gui", "color", "security", "stability")


def _r(
    title: str,
    severity: str,
    family: str,
    remediation: str,
    automated: bool = False,
    suggested_fix: str | None = None,
) -> dict[str, object]:
    return {
        "title": title,
        "severity": severity,
        "family": family,
        "remediation": remediation,
        "automated": automated,
        "suggested_fix": suggested_fix,
    }


# ---------------------------------------------------------------------------
# The v4 rulebook. IDs, titles, families and the [A]/[M] automation split are
# the source of truth used by the CLI, JSON report, and SKILL.md tables.
# ---------------------------------------------------------------------------
RULES: dict[str, dict[str, object]] = {
    # --- FOLIA: migration and region correctness --------------------------
    "FOLIA001": _r("folia-supported flag in descriptor", "high", "folia", "Add `folia-supported: true` to plugin.yml or paper-plugin.yml only after the other Folia findings are fixed.", True),
    "FOLIA002": _r("No legacy Bukkit scheduler outside the fallback", "high", "folia", "Route scheduling through one SchedulerFacade; keep the legacy scheduler only in the non-Folia branch.", True),
    "FOLIA003": _r("No synchronous teleport", "high", "folia", "Replace teleport() with teleportAsync() and handle the completion without blocking.", True, "teleportAsync"),
    "FOLIA004": _r("Region scheduler delay and period are at least 1 tick", "medium", "folia", "Use a delay and period of at least 1 tick; zero throws or is clamped depending on the API.", True),
    "FOLIA005": _r("No shared mutable static state", "high", "folia", "Remove static mutable state or use ConcurrentHashMap, CopyOnWriteArrayList, or Atomic types.", True),
    "FOLIA006": _r("Runtime Folia detection with plain-Bukkit fallback", "high", "folia", 'Detect Folia with Class.forName("io.papermc.paper.threadedregions.RegionizedServer") or ServerBuildInfo and keep a plain-Bukkit fallback.', True),
    "FOLIA007": _r("Single scheduling facade", "medium", "folia", "Keep every scheduler lookup and call inside one SchedulerFacade class.", True),
    "FOLIA008": _r("NMS, packet and reflection access is isolated and reviewed", "high", "folia", "Replace NMS/craftbukkit access with a Paper API; if impossible, isolate it in one reviewed adapter on the owning thread.", True),
    "FOLIA009": _r("Measure hot events with Spark before changing them", "medium", "folia", "Capture a Spark profile before changing PlayerMoveEvent/BlockPhysicsEvent and record the evidence with `spark-measured:`.", True),
    "FOLIA010": _r("Entity-scheduled tasks check isValid and use the retired callback", "high", "folia", "Check entity.isValid() before and inside the task and pass the retired callback.", True),
    "FOLIA011": _r("Never use the region scheduler for entity work", "high", "folia", "Use entity.getScheduler() for entity-owned work instead of the region scheduler.", True),
    "FOLIA012": _r("Async scheduler only for I/O, never world access", "high", "folia", "Move block, entity, and world mutation off the async scheduler and onto the owning region or entity scheduler.", True),
    "FOLIA013": _r("Do not use Bukkit.isPrimaryThread as a Folia safety guard", "high", "folia", "Use ownership-aware scheduling through the entity or region scheduler, not isPrimaryThread().", True),
    "FOLIA014": _r("Cross-region state is not shared", "high", "folia", "Confine state to the owning region or pass immutable snapshots across regions.", False),

    # --- ARCH: modern plugin architecture and structure -------------------
    "ARCH001": _r("Valid plugin descriptor with name, version, main and api-version", "high", "architecture", "Provide plugin.yml or paper-plugin.yml with name, version, main, and api-version.", True),
    "ARCH002": _r("paper-plugin.yml only for Paper-only plugins", "medium", "architecture", "Use plugin.yml for Bukkit-compatible plugins; if both descriptors exist, keep name and version aligned.", True),
    "ARCH003": _r("Paper API is compileOnly and not shaded", "medium", "architecture", "Declare the Paper API as compileOnly/provided and never bundle server classes.", True),
    "ARCH004": _r("Shaded external libraries are relocated", "medium", "architecture", "Relocate every shaded library with Shadow or the Maven Shade plugin.", False),
    "ARCH005": _r("Java version matches the target and is 21 or newer", "medium", "architecture", "Set the Maven/Gradle toolchain and release to Java 21 or newer for modern Paper.", True),
    "ARCH006": _r("Feature-oriented package layout", "low", "architecture", "Use commands/, listeners/, services/, storage/, config/, gui/, compat/, util/ or package-by-feature.", False),
    "ARCH007": _r("Register in onEnable and clean up in onDisable", "medium", "architecture", "Register listeners and commands in onEnable and unregister or cancel them in onDisable.", True),
    "ARCH008": _r("Config as a validated POJO with defaults", "low", "architecture", "Load config once into a typed record with defaults and validation; pass it around.", False),
    "ARCH009": _r("Commands registered in one place with declared permissions", "medium", "architecture", "Register every command once in onEnable and declare permissions in the descriptor.", True),
    "ARCH010": _r("Listeners registered in one place", "low", "architecture", "Keep listener registration in one visible block in onEnable.", False),
    "ARCH011": _r("No God class; main class only wires", "medium", "architecture", "Split large classes by feature; keep the main class to composition and lifecycle.", True),
    "ARCH012": _r("Public API separated from internal implementation", "low", "architecture", "Move public types into an api/ package and keep implementation packages internal.", False),
    "ARCH013": _r("PluginBootstrap and LifecycleEvents.COMMANDS for Paper Brigadier", "medium", "architecture", "Use PluginBootstrap plus LifecycleEvents.COMMANDS when using the Paper plugin loader.", False),
    "ARCH014": _r("getCommand result is null-checked before use", "medium", "architecture", "Check the PluginCommand for null and fail with a clear IllegalStateException when absent.", True),
    "ARCH015": _r("Bounded, named thread pools shut down on disable", "medium", "architecture", "Use a bounded named ExecutorService and shut it down in onDisable.", True),
    "ARCH016": _r("README, CHANGELOG, LICENSE and versioning are present", "low", "architecture", "Add README, CHANGELOG, LICENSE, and a clear versioning scheme.", False),

    # --- PERF: performance and memory ------------------------------------
    "PERF001": _r("No static Player, Entity, World or Chunk references", "high", "performance", "Store UUIDs or primitives, resolve the entity when needed, and invalidate on quit.", True),
    "PERF002": _r("No synchronous chunk loads on the tick thread", "high", "performance", "Use world.getChunkAtAsync(x, z, true) and continue in the callback.", True, "getChunkAtAsync"),
    "PERF003": _r("No blocking file, DB or HTTP work on the tick thread", "high", "performance", "Move file/DB/HTTP work to an async scheduler and return to the region thread for world changes.", True),
    "PERF004": _r("Hot events return early before expensive work", "medium", "performance", "Check the cheap condition first and return immediately when nothing changed.", False),
    "PERF005": _r("Use ignoreCancelled = true where appropriate", "medium", "performance", "Add ignoreCancelled = true to handlers that must not process cancelled events.", True),
    "PERF006": _r("MONITOR never modifies the event", "medium", "performance", "Move event mutation to HIGHEST and keep MONITOR read-only.", True),
    "PERF007": _r("Cache NamespacedKey as static final", "low", "performance", "Extract NamespacedKey constants as private static final fields.", False),
    "PERF008": _r("Avoid allocating in hot loops", "medium", "performance", "Precompute or cache values and use StringBuilder outside the loop.", True),
    "PERF009": _r("Bounded thread pools and queues", "medium", "performance", "Use a bounded executor and queue with an explicit rejection policy.", True),
    "PERF010": _r("HikariCP for DB; no per-query connection", "high", "performance", "Use a shared HikariDataSource with a bounded pool and close it on disable.", True),
    "PERF011": _r("Spark/MSPT baseline before and after", "high", "performance", "Capture and record Spark/MSPT numbers before and after each optimization.", False),
    "PERF012": _r("Avoid huge getNearbyEntities radius", "medium", "performance", "Cap the radius, filter with an AABB, and page large result sets.", True),
    "PERF013": _r("Avoid Bukkit.getPlayer in loops", "medium", "performance", "Index players by UUID or snapshot the lookup outside the loop.", True),
    "PERF014": _r("Use PDC, not lore or name, for data", "medium", "performance", "Store identity in the PersistentDataContainer with a NamespacedKey.", True),
    "PERF015": _r("Prefer PreCreatureSpawnEvent where available", "low", "performance", "Cancel expensive spawns early with PreCreatureSpawnEvent.", False),
    "PERF016": _r("Avoid MiniMessage.deserialize in hot paths; cache Components", "medium", "performance", "Cache parsed Components and never deserialize the same static text per tick or per event.", True),
    "PERF017": _r("getBlockAt only on the owning region thread", "high", "performance", "Hop to the region or entity scheduler before touching blocks.", True),
    "PERF018": _r("GUI click handler checks the holder before heavy work", "medium", "performance", "Return immediately unless event.getInventory().getHolder() is your menu holder.", True),
    "PERF019": _r("Avoid event storms; batch or debounce", "medium", "performance", "Debounce or batch frequent events and coalesce repeated state updates.", False),
    "PERF020": _r("No Thread.sleep on the tick thread", "high", "performance", "Replace Thread.sleep with a scheduler task or move the work off the tick thread.", True),

    # --- GUI: inventory menus --------------------------------------------
    "GUI001": _r("Use a custom InventoryHolder; never compare title strings", "high", "gui", "Give every menu a dedicated InventoryHolder and compare the holder, not the title.", True),
    "GUI002": _r("Always cancel InventoryClickEvent in custom menus", "high", "gui", "Call event.setCancelled(true) before acting on a click in your menu.", True),
    "GUI003": _r("Always cancel InventoryDragEvent in custom menus", "high", "gui", "Call event.setCancelled(true) in every InventoryDragEvent handler for your menu.", True),
    "GUI004": _r("Process only clicks in the top inventory", "high", "gui", "Return unless event.getClickedInventory() == event.getInventory().", True),
    "GUI005": _r("Tag buttons with PDC action keys; no hardcoded slot actions", "high", "gui", "Store a PDC action key on every button and dispatch on that key, not on a slot number.", True),
    "GUI006": _r("Cache NamespacedKey as static final", "low", "gui", "Extract every NamespacedKey into a private static final field.", True),
    "GUI007": _r("Debounce fast clicks (150-200 ms)", "medium", "gui", "Track the last click per player and ignore clicks within 150-200 ms.", True),
    "GUI008": _r("Handle shift-click, number keys, double-click, drop and cursor", "medium", "gui", "Cancel or route shift-clicks, number keys, double-clicks, drops, and cursor actions explicitly.", True),
    "GUI009": _r("Clean up on InventoryCloseEvent and PlayerQuitEvent", "low", "gui", "Remove per-viewer menu state on close and on quit.", False),
    "GUI010": _r("Pagination for large menus", "low", "gui", "Render only the visible page and serialize the page index in the holder.", False),
    "GUI011": _r("Async data loads show a placeholder then update on the region thread", "medium", "gui", "Render a placeholder, load asynchronously, then update the inventory on the player's region thread.", False),
    "GUI012": _r("No item duplication: atomic transaction, re-check inventory", "high", "gui", "Re-check the item and inventory atomically before removing or adding items; debounce the click.", True),
    "GUI013": _r("PDC tamper check for custom items", "medium", "gui", "Store an identifier plus a signature or hash in the PDC and verify both before trusting an item.", False),
    "GUI014": _r("Open inventory only on the entity or region thread", "high", "gui", "Never call openInventory from an async continuation; schedule it on the player's entity or region scheduler.", True),
    "GUI015": _r("Use Adventure Component titles", "medium", "gui", "Call Bukkit.createInventory(holder, size, Component.text(...)) with an Adventure Component title.", True),
    "GUI016": _r("InvUI or Menu Type API is an optional documented choice", "low", "gui", "Document whether you use InvUI, the Menu Type API, or the Paper inventory API.", False),
    "GUI017": _r("No reliance on item display name or lore for identity", "medium", "gui", "Identify items through PDC keys, never by comparing display name or lore.", True),
    "GUI018": _r("Cursor safety: return or clear the cursor on close", "low", "gui", "Return or clear the cursor item when the menu closes so it cannot be lost.", False),
    "GUI019": _r("Pagination without bounds check", "high", "gui", "Clamp page index between 0 and pageCount - 1 before indexing.", True),

    # --- COLOR: text, MiniMessage, gradients ------------------------------
    "COLOR001": _r("No ChatColor or section-sign codes in new code", "medium", "color", "Replace ChatColor and section-sign codes with Adventure Components or MiniMessage.", True, "minimessage"),
    "COLOR002": _r("Hex colors #RRGGBB are supported", "low", "color", "Use MiniMessage hex syntax <#RRGGBB> instead of legacy ampersand-hash codes.", True),
    "COLOR003": _r("Gradients used for branding", "low", "color", "Use <gradient:#start:#end> for branded headings.", False),
    "COLOR004": _r("Rainbow and transition used sparingly", "low", "color", "Avoid overusing <rainbow> and <transition>; keep text readable.", False),
    "COLOR005": _r("Player input inserted with Placeholder.unparsed", "high", "color", "Insert player input with Placeholder.unparsed(name, input), never by concatenating it into the template.", True),
    "COLOR006": _r("Trusted components inserted with Placeholder.component", "medium", "color", "Use Placeholder.component only for trusted Component values, never for raw player text.", True),
    "COLOR007": _r("Never parse player input as MiniMessage", "high", "color", "Escape tags with MiniMessage.miniMessage().escapeTags(input) or use Placeholder.unparsed.", True),
    "COLOR008": _r("Strip click, hover and insertion from player-controlled output", "high", "color", "Strip click/hover/insertion tags and use Placeholder.unparsed before sending player text.", True),
    "COLOR009": _r("Legacy config migrated once via LegacyComponentSerializer", "medium", "color", "Migrate legacy strings once at config load with LegacyComponentSerializer.", False),
    "COLOR010": _r("Use ComponentLogger for plugin logs", "low", "color", "Log with ComponentLogger and Adventure Components instead of legacy color codes.", True),
    "COLOR011": _r("Title, BossBar, ActionBar and Sound use Adventure", "medium", "color", "Send titles, action bars, boss bars, and sounds through Adventure APIs.", True),
    "COLOR012": _r("Item displayName and lore use Component", "medium", "color", "Use editMeta(meta -> meta.displayName(Component.text(...))) and Component lore.", True),
    "COLOR013": _r("Use TextDisplay or ItemDisplay for holograms", "low", "color", "Prefer TextDisplay/ItemDisplay entities over armor stands and legacy name tags.", False),
    "COLOR014": _r("Use DataComponentTypes for modern item data", "low", "color", "Use DataComponentTypes and ItemStack#setData rather than raw NBT strings.", False),

    # --- SEC: security, exploitation, input -------------------------------
    "SEC001": _r("Permission check on every command root and subcommand", "critical", "security", "Declare and check sender.hasPermission(...) before any command work.", True),
    "SEC002": _r("Console and non-player handling is explicit", "medium", "security", "Use sender instanceof Player before casting; handle console explicitly.", True),
    "SEC003": _r("Least-privilege default permissions", "high", "security", "Use default: false or op only where appropriate; never default: op for player commands.", True),
    "SEC004": _r("No setOp(true) from command paths", "critical", "security", "Remove op escalation from commands and use a dedicated permission node.", True),
    "SEC005": _r("No dispatchCommand with unvalidated user input", "high", "security", "Allowlist the command and arguments before dispatchCommand.", True),
    "SEC006": _r("No Runtime.exec or ProcessBuilder with user input", "critical", "security", "Remove OS command execution from player input; use fixed argument lists and allowlisted operations only.", True),
    "SEC007": _r("No Class.forName, setAccessible, Unsafe or MethodHandles without review", "high", "security", "Isolate and document reflection; never use it on player-controlled names.", True),
    "SEC008": _r("No ObjectInputStream, unsafe YAML, ScriptEngine or URLClassLoader", "critical", "security", "Use a typed, validated parser; enable SafeConstructor when loading YAML.", True),
    "SEC009": _r("SQL uses PreparedStatement placeholders only", "critical", "security", "Replace concatenated SQL with PreparedStatement placeholders and bound parameters.", True),
    "SEC010": _r("DB resources closed with try-with-resources", "high", "security", "Open Connection, Statement, and ResultSet in try-with-resources.", True),
    "SEC011": _r("Numeric validation: isFinite, bounds, overflow, cents or BigDecimal", "high", "security", "Reject non-finite, out-of-range, or overflowing numbers and use BigDecimal or integer cents for money.", True),
    "SEC012": _r("UUID parsing validated", "medium", "security", "Wrap UUID.fromString in try/catch for IllegalArgumentException.", True),
    "SEC013": _r("Path traversal: canonicalize and stay under root", "critical", "security", "Resolve against a fixed root, call normalize/toRealPath, and require startsWith(root).", True),
    "SEC014": _r("Zip slip and zip bomb protections", "critical", "security", "Validate every entry name stays under the destination and cap entry count and total size.", True),
    "SEC015": _r("SSRF: HTTPS allowlist, timeout, no redirects, private IP block", "high", "security", "Allowlist HTTPS hosts, block private/link-local addresses, disable redirects, and set timeouts.", True),
    "SEC016": _r("MiniMessage injection: use Placeholder.unparsed and strip click/hover/insertion", "high", "security", "Use Placeholder.unparsed for player text and strip click/hover/insertion tags.", True),
    "SEC017": _r("PDC tamper check: identifier plus signature, not lore", "medium", "security", "Store an identifier and an HMAC signature in the PDC and verify both before trusting an item.", True),
    "SEC018": _r("Item dupe race: entity-thread inventory, debounce, atomic re-check", "high", "security", "Mutate inventories on the owning thread, debounce clicks, and re-check the item atomically before remove/add.", True),
    "SEC019": _r("Book, sign, tab-complete and packet DoS caps and rate limits", "high", "security", "Cap page length, entry count, packet rate, and tab-complete results; add a per-player rate limit.", True),
    "SEC020": _r("Rate-limit commands and webhooks", "medium", "security", "Add a token bucket or cooldown per sender for expensive commands and webhooks.", True),
    "SEC021": _r("No hardcoded secrets; no secrets in logs", "critical", "security", "Remove the value, rotate it, and load configuration from a non-committed source.", True),
    "SEC022": _r("Webhook URL validation and rate limit", "medium", "security", "Validate the webhook host over HTTPS and rate-limit outbound calls.", True),
    "SEC023": _r("Update checker is opt-in; no surprise outbound calls", "medium", "security", "Make update checks opt-in and document every outbound request.", True),
    "SEC024": _r("No logging of passwords, tokens or session data", "high", "security", "Redact credentials and session data before logging.", True),
    "SEC025": _r("Config injection: validate keys, no arbitrary class instantiation", "medium", "security", "Map allowed config names to classes explicitly; never instantiate a class named by config.", True),
    "SEC026": _r("Placeholder injection: do not parse third-party placeholders into trusted components", "medium", "security", "Insert third-party placeholder output with Placeholder.unparsed or sanitize it first.", True),
    "SEC027": _r("Command suggestion injection: validate tab-complete input", "medium", "security", "Validate and allowlist tab-complete input before using it.", True),
    "SEC028": _r("World and block protections: no unauthorized block or entity mutation", "high", "security", "Check region ownership and permission before mutating blocks or entities.", False),
    "SEC029": _r("PlayerCommandPreprocessEvent handlers must not trust the raw string", "high", "security", "Parse the raw command safely and allowlist what you dispatch or execute.", True),
    "SEC030": _r("Permission wildcard * must not be assumed", "medium", "security", "Check explicit permission nodes instead of hasPermission(\"*\").", True),

    # --- STAB: stability, lifecycle, data ---------------------------------
    "STAB001": _r("onDisable flushes DB, closes pools and cancels tasks", "high", "stability", "Flush pending writes, close database pools, and cancel owned tasks in onDisable.", True),
    "STAB002": _r("Lifecycle wrapped with meaningful error logging", "medium", "stability", "Wrap lifecycle code with contextual logging and disable the plugin on fatal failure.", False),
    "STAB003": _r("Config validation with defaults and clear errors", "high", "stability", "Read config with defaults, validate ranges and types, and throw a clear error when invalid.", True),
    "STAB004": _r("/reload is safe or explicitly unsupported", "medium", "stability", "Either support /reload fully or reject it and tell users to restart.", True),
    "STAB005": _r("DB schema version and migrations", "medium", "stability", "Version the schema and apply ordered migrations at startup.", True),
    "STAB006": _r("Transactions and idempotency for economy and inventory data", "high", "stability", "Use a transaction and idempotency key for every economy or inventory update.", False),
    "STAB007": _r("Timeouts and retries on network/DB", "medium", "stability", "Set connect and read timeouts and add a bounded retry policy.", True),
    "STAB008": _r("Bounded queues with a rejection policy", "medium", "stability", "Use a bounded queue and define what happens when it is full.", False),
    "STAB009": _r("Graceful degradation when a dependency is missing", "medium", "stability", "Check soft dependencies and disable only the affected feature when missing.", False),
    "STAB010": _r("Feature flags and config toggles", "low", "stability", "Put optional features behind config toggles with safe defaults.", False),
    "STAB011": _r("Diagnostics: /plugin status and health check", "low", "stability", "Add a status/health command showing DB, tasks, and dependency state.", False),
    "STAB012": _r("No silent catch (Exception e) {}", "high", "stability", "Log the exception with context and handle or rethrow; never swallow it silently.", True),
    "STAB013": _r("No System.exit in plugin code", "critical", "stability", "Never exit the JVM from a plugin; disable the plugin and log the failure.", True),
    "STAB014": _r("Clear IllegalStateException messages with plugin name", "medium", "stability", "Include the plugin name and the failed operation in every IllegalStateException message.", True),
    "STAB015": _r("PlayerQuitEvent cleanup of per-player state", "medium", "stability", "Remove per-player state in PlayerQuitEvent.", False),
    "STAB016": _r("Chunk and entity unload cleanup where applicable", "medium", "stability", "Remove map entries when chunks or entities unload.", False),
    "STAB017": _r("Data backup before destructive migration", "high", "stability", "Back up data before a destructive schema or config migration.", False),
    "STAB018": _r("Version compatibility check at startup", "low", "stability", "Check server and plugin version compatibility at startup and warn clearly.", False),
}


@dataclass(frozen=True)
class Finding:
    rule: str
    severity: str
    title: str
    file: str
    line: int
    message: str
    snippet: str
    fix: str
    remediation: str
    automated: bool
    suggested_fix: str | None = None


def _rel(path: Path, root: Path) -> str:
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        return path.as_posix()


def _line_of(text: str, index: int) -> int:
    return text.count("\n", 0, index) + 1


def _snippet(line: str, limit: int = 200) -> str:
    cleaned = line.strip()
    return cleaned if len(cleaned) <= limit else cleaned[: limit - 3] + "..."


def _finding(
    rule: str,
    file: str,
    line: int,
    message: str | None = None,
    snippet: str = "",
) -> Finding:
    meta = RULES[rule]
    remediation = str(meta["remediation"])
    return Finding(
        rule=rule,
        severity=str(meta["severity"]),
        title=str(meta["title"]),
        file=file,
        line=max(1, line),
        message=message or str(meta["title"]),
        snippet=snippet,
        fix=remediation,
        remediation=remediation,
        automated=bool(meta.get("automated")),
        suggested_fix=meta.get("suggested_fix") if isinstance(meta.get("suggested_fix"), str) else None,
    )


_EXCLUDED_SOURCE_DIRS = frozenset({".git", "target", "build", "out", ".gradle", ".idea"})


def _source_files(root: Path) -> list[Path]:
    return sorted(
        path
        for path in root.rglob("*.java")
        if not _EXCLUDED_SOURCE_DIRS.intersection(path.relative_to(root).parts[:-1])
    )


def _descriptor_files(root: Path) -> list[Path]:
    names = ("plugin.yml", "paper-plugin.yml")
    return [path for name in names for path in sorted(root.rglob(name))]


def _commands_without_permission(text: str) -> list[tuple[int, str]]:
    """Return (line, command) for command blocks lacking a permission line."""
    lines = text.splitlines()
    out: list[tuple[int, str]] = []
    in_commands = False
    index = 0
    while index < len(lines):
        raw = lines[index]
        stripped = raw.strip()
        indent = len(raw) - len(raw.lstrip())
        if stripped.startswith("commands:"):
            in_commands = True
            index += 1
            continue
        if in_commands:
            if not stripped or stripped.startswith("#"):
                index += 1
                continue
            if indent == 0:
                in_commands = False
                continue
            if stripped.endswith(":") and indent <= 2:
                command = stripped[:-1].strip()
                block: list[str] = []
                probe = index + 1
                while probe < len(lines):
                    inner = lines[probe]
                    inner_stripped = inner.strip()
                    inner_indent = len(inner) - len(inner.lstrip())
                    if inner_stripped and inner_indent <= indent:
                        break
                    block.append(inner_stripped)
                    probe += 1
                if not any(entry.startswith("permission:") for entry in block):
                    out.append((index + 1, command))
                index = probe
                continue
        index += 1
    return out


def scan_descriptors(root: Path) -> list[Finding]:
    findings: list[Finding] = []
    for path in _descriptor_files(root):
        text = path.read_text(encoding="utf-8", errors="replace")
        rel = _rel(path, root)
        if not re.search(r"^\s*folia-supported\s*:\s*true\b", text, re.MULTILINE):
            findings.append(
                _finding("FOLIA001", rel, 1, "plugin descriptor does not declare folia-supported: true", "folia-supported: false/absent")
            )
        for field in ("name", "version", "main", "api-version"):
            if not re.search(rf"^\s*{re.escape(field)}\s*:", text, re.MULTILINE):
                findings.append(_finding("ARCH001", rel, 1, f"descriptor is missing required field '{field}'"))
        for line_no, line in enumerate(text.splitlines(), start=1):
            if re.search(r"^\s*default\s*:\s*op\b", line):
                findings.append(_finding("SEC003", rel, line_no, "permission defaults to op", _snippet(line)))
        for line_no, command in _commands_without_permission(text):
            findings.append(
                _finding("SEC001", rel, line_no, f"command '{command}' is declared without a permission node")
            )
    descriptors = sorted(p for p in _descriptor_files(root) if p.parent == root)
    if len(descriptors) > 1:
        by_name = {path.name: path.read_text(encoding="utf-8", errors="replace") for path in descriptors}
        plugin = by_name.get("plugin.yml", "")
        paper = by_name.get("paper-plugin.yml", "")
        def field_value(text: str, name: str) -> str:
            m = re.search(rf"^\s*{name}\s*:\s*['\"]?([^\s'\"]+)", text, re.MULTILINE)
            return m.group(1) if m else ""
        if field_value(plugin, "name") != field_value(paper, "name") or field_value(plugin, "version") != field_value(paper, "version"):
            findings.append(
                _finding("ARCH002", _rel(descriptors[1], root), 1, "plugin.yml and paper-plugin.yml disagree on name or version", "")
            )
    return findings


def _scan_folia(root: Path, path: Path, text: str) -> list[Finding]:
    rel = _rel(path, root)
    out: list[Finding] = []
    source_lines = text.splitlines()

    def add(rule: str, line: int, message: str | None = None) -> None:
        snippet = _snippet(source_lines[line - 1]) if 0 < line <= len(source_lines) else ""
        out.append(_finding(rule, rel, line, message, snippet))

    def lines(regex: re.Pattern[str], rule: str, skip: re.Pattern[str] | None = None) -> None:
        for index, line in enumerate(source_lines, start=1):
            if regex.search(line) and not (skip and skip.search(line)):
                add(rule, index)

    # FOLIA002: the legacy scheduler is only acceptable in a fallback branch of
    # a class that also performs runtime Folia detection.
    if not (FOLIA_MARKER_RE.search(text) or "ServerBuildInfo" in text):
        lines(LEGACY_SCHEDULER_RE, "FOLIA002")

    lines(TELEPORT_RE, "FOLIA003")
    lines(ZERO_DELAY_RE, "FOLIA004")

    for index, line in enumerate(source_lines, start=1):
        if STATIC_COLLECTION_RE.search(line) and not re.search(
            r"ConcurrentHashMap|ConcurrentLinked|CopyOnWriteArrayList|\bAtomic", line
        ):
            add("FOLIA005", index)
        elif STATIC_MUTABLE_RE.search(line) and not re.search(
            r"\b(?:logger|LOG|LOGGER)\b", line
        ):
            add("FOLIA005", index)

    if FOLIA_SCHEDULER_RE.search(text) and not (
        FOLIA_MARKER_RE.search(text) or "ServerBuildInfo" in text
    ):
        match = FOLIA_SCHEDULER_RE.search(text)
        assert match is not None
        add("FOLIA006", _line_of(text, match.start()), "Folia scheduler used without runtime platform detection")

    scheduler_hit = FOLIA_SCHEDULER_RE.search(text) or LEGACY_SCHEDULER_RE.search(text)
    is_facade = "Facade" in path.name or re.search(r"\bclass\s+\w*Facade\b", text) is not None
    if scheduler_hit and not is_facade:
        add("FOLIA007", _line_of(text, scheduler_hit.start()), "scheduler access lives outside a SchedulerFacade boundary")

    lines(NMS_RE, "FOLIA008")

    if HOT_EVENT_RE.search(text) and "spark-measured" not in text:
        match = HOT_EVENT_RE.search(text)
        assert match is not None
        add("FOLIA009", _line_of(text, match.start()), "hot event handler has no spark-measured marker")

    if ENTITY_SCHEDULER_RE.search(text) and not re.search(r"\bisValid\s*\(", text):
        match = ENTITY_SCHEDULER_RE.search(text)
        assert match is not None
        add("FOLIA010", _line_of(text, match.start()), "entity scheduler use without isValid()/retired handling")

    region_for_entity = re.compile(
        r"getRegionScheduler\s*\(\s*\)[^;\n]{0,300}\b(?:player|entity)\b",
        re.IGNORECASE,
    )
    for match in region_for_entity.finditer(text):
        add("FOLIA011", _line_of(text, match.start()), "region scheduler scheduled work for an entity")

    async_world = re.compile(
        r"(?:runTaskAsynchronously|getAsyncScheduler\s*\(\s*\)[^;]{0,160}?\.(?:runNow|runDelayed|runAtFixedRate))"
        r"[^;]{0,350}?(setBlock\s*\(|setType\s*\(|createExplosion\s*\(|dropItem\s*\(|strikeLightning\s*\()",
        re.DOTALL,
    )
    for match in async_world.finditer(text):
        add("FOLIA012", _line_of(text, match.start(1)), f"async task mutates world with {match.group(1).rstrip('(')}")

    lines(re.compile(r"(?:Bukkit|server|getServer\s*\(\s*\))\s*\.\s*isPrimaryThread\s*\("), "FOLIA013")
    return out


def _minimessage_untrusted_calls(text: str) -> list[tuple[int, str, str]]:
    """Return (line, snippet, call arguments) for MiniMessage.deserialize on user input."""
    out: list[tuple[int, str, str]] = []
    pattern = re.compile(r"MiniMessage[^;]*?\.deserialize\s*\(([^;]*)\)\s*;", re.DOTALL)
    source_lines = text.splitlines()
    for match in pattern.finditer(text):
        args = match.group(1)
        if re.search(r"Placeholder\.(?:unparsed|component)\s*\(", args):
            continue
        if not re.search(r"args\[|getMessage\s*\(|getInput\s*\(|readLine\s*\(", args):
            continue
        if re.search(r"escapeTags\s*\(|sanitize\s*\(", args):
            continue
        line = _line_of(text, match.start())
        snippet = _snippet(source_lines[line - 1]) if 0 < line <= len(source_lines) else ""
        out.append((line, snippet, args))
    return out


def _scan_security(root: Path, path: Path, text: str) -> list[Finding]:
    rel = _rel(path, root)
    out: list[Finding] = []
    source_lines = text.splitlines()

    def add(rule: str, line: int, message: str | None = None) -> None:
        snippet = _snippet(source_lines[line - 1]) if 0 < line <= len(source_lines) else ""
        out.append(_finding(rule, rel, line, message, snippet))

    def lines(regex: re.Pattern[str], rule: str, skip: re.Pattern[str] | None = None) -> None:
        for index, line in enumerate(source_lines, start=1):
            if regex.search(line) and not (skip and skip.search(line)):
                add(rule, index)

    if any(token in text for token in COMMAND_HANDLERS):
        if not re.search(r"\bhasPermission\s*\(|\bisOp\s*\(", text):
            first = re.search(r"\bonCommand\s*\(", text)
            add("SEC001", _line_of(text, first.start()) if first else 1, "command handler never checks sender permission")

    lines(re.compile(r"\(\s*Player\s*\)\s*sender\b"), "SEC002", re.compile(r"instanceof\s+Player"))
    lines(AUTH_BYPASS_RE, "SEC004")
    lines(
        re.compile(r"(?:Bukkit\s*\.\s*)?dispatchCommand\s*\([^;]*(?:args\[|getMessage\s*\(|getInput\s*\(|readLine\s*\()"),
        "SEC005",
    )
    lines(
        re.compile(
            r"(?:Runtime\s*\.\s*getRuntime\s*\(\s*\)\s*\.\s*exec|new\s+ProcessBuilder)\s*[^;]*"
            r"(?:args\[|getMessage\s*\(|getInput\s*\(|readLine\s*\()"
        ),
        "SEC006",
    )
    lines(
        re.compile(r"\bClass\.forName\s*\(|\.setAccessible\s*\(\s*true\s*\)|\bsun\.misc\.Unsafe\b|\bMethodHandles\s*\."),
        "SEC007",
        re.compile(r"RegionizedServer"),
    )
    lines(re.compile(r"\bObjectInputStream\b|\bScriptEngine\b|\bScriptEngineManager\b|\bURLClassLoader\b|\bXMLDecoder\b"), "SEC008")
    if "new Yaml(" in text and "SafeConstructor" not in text:
        match = re.search(r"new\s+Yaml\s*\(", text)
        assert match is not None
        add("SEC008", _line_of(text, match.start()), "YAML loaded without SafeConstructor")
    lines(SQL_CONCAT_RE, "SEC009")
    if re.search(r"getConnection\s*\(|prepareStatement\s*\(|createStatement\s*\(|executeQuery\s*\(|executeUpdate\s*\(", text):
        if not re.search(r"try\s*\(\s*(?:final\s+)?(?:Connection|PreparedStatement|Statement|ResultSet)\b", text) and not re.search(r"\.close\s*\(", text):
            match = re.search(r"getConnection\s*\(|prepareStatement\s*\(|createStatement\s*\(|executeQuery\s*\(|executeUpdate\s*\(", text)
            assert match is not None
            add("SEC010", _line_of(text, match.start()), "JDBC resources are neither in try-with-resources nor closed")
    numeric = list(
        re.finditer(
            r"(?:Integer|Long|Double|Float)\s*\.\s*parse(?:Int|Long|Double|Float)\s*\(\s*(?:args\[|getMessage\s*\(|getInput\s*\(|readLine\s*\()",
            text,
        )
    )
    if numeric and not re.search(
        r"isFinite\s*\(|Math\.(?:min|max)\s*\(|MIN_VALUE|MAX_VALUE|if\s*\([^)]*(?:<|>)\s*\d",
        text,
    ):
        add("SEC011", _line_of(text, numeric[0].start()), "numeric input parsed without a bounds or finite check")
    lines(re.compile(r"UUID\s*\.\s*fromString\s*\(\s*(?:args\[|getMessage\s*\(|getInput\s*\(|readLine\s*\()"), "SEC012")
    if not re.search(r"normalize\s*\(|startsWith\s*\(|toRealPath\s*\(|getCanonical", text):
        lines(
            re.compile(r"(?:new\s+File|Paths\.get|Path\.of)\s*\([^;]*(?:args\[|getMessage\s*\(|getInput\s*\(|readLine\s*\()"),
            "SEC013",
        )
    if re.search(r"\bZipEntry\b|\bZipInputStream\b|\bZipFile\b", text) and not re.search(
        r"startsWith\s*\(|toRealPath\s*\(|normalize\s*\(|MAX_ENTRIES|MAX_SIZE", text
    ):
        match = re.search(r"\bZipEntry\b|\bZipInputStream\b|\bZipFile\b", text)
        assert match is not None
        add("SEC014", _line_of(text, match.start()), "archive extraction has no zip-slip/zip-bomb guard")
    lines(SSRF_RE, "SEC015")
    mm_calls = _minimessage_untrusted_calls(text)
    for line, _snippet_text, _args in mm_calls:
        add("SEC016", line, "MiniMessage parses player-controlled input without Placeholder.unparsed/escapeTags")
    lines(
        re.compile(r"getPersistentDataContainer\s*\(\)\s*\.\s*get\s*\([^;]*\)\s*\.\s*equals"),
        "SEC017",
    )
    for name, line, _body_start, body in _methods(text):
        if "InventoryClickEvent" in text[max(0, _body_start - 240) : _body_start]:
            if re.search(r"\.(?:setItem|addItem|removeItem|setAmount)\s*\(", body) and not re.search(
                r"lastClick|cooldown|debounce|currentTimeMillis|nanoTime|synchronized|containsAtLeast|recheck",
                text,
            ):
                add("SEC018", line, f"{name} mutates an inventory on click without an atomic/debounced re-check")
    if re.search(r"\bBookMeta\b|\bsetPages\s*\(|\baddPage\s*\(", text) and not re.search(
        r"MAX_|limit|cap\b|Math\.min|subList|length\s*\(\s*\)\s*>|size\s*\(\s*\)\s*>", text, re.IGNORECASE
    ):
        match = re.search(r"\bBookMeta\b|\bsetPages\s*\(|\baddPage\s*\(", text)
        assert match is not None
        add("SEC019", _line_of(text, match.start()), "book/sign content has no length or page cap")
    if re.search(r"PluginMessageEvent|PluginMessageListener", text) and not re.search(
        r"cooldown|rateLimit|debounce|MAX_|limit", text, re.IGNORECASE
    ):
        match = re.search(r"PluginMessageEvent|PluginMessageListener", text)
        assert match is not None
        add("SEC019", _line_of(text, match.start()), "plugin message handler has no rate limit or size cap")
    if any(token in text for token in COMMAND_HANDLERS):
        expensive = re.search(
            r"getOnlinePlayers\s*\(|getWorlds\s*\(|broadcastMessage\s*\(|getPersistentDataContainer\s*\(|"
            r"executeQuery\s*\(|executeUpdate\s*\(|new\s+URL\s*\(",
            text,
        )
        if expensive and not re.search(
            r"\b(?:cooldown|lastUse|rateLimit|debounce|throttle|tokenBucket|Bucket)\b", text, re.IGNORECASE
        ):
            add("SEC020", _line_of(text, expensive.start()), "expensive command path has no rate limit")
    lines(SECRET_RE, "SEC021")
    if re.search(r"webhook", text, re.IGNORECASE) and re.search(r"new\s+URL|HttpClient|HttpRequest|openConnection", text):
        if not re.search(r"allowlist|ALLOWED|https://|rateLimit|cooldown", text, re.IGNORECASE):
            match = re.search(r"webhook", text, re.IGNORECASE)
            assert match is not None
            add("SEC022", _line_of(text, match.start()), "outbound webhook call without allowlist or rate limit")
    if re.search(r"update", text, re.IGNORECASE) and re.search(r"new\s+URL|HttpClient|HttpRequest", text) and "onEnable" in text:
        if not re.search(r"getConfig\s*\(\)\s*\.\s*getBoolean\s*\([^)]*update", text, re.IGNORECASE):
            match = re.search(r"new\s+URL|HttpClient|HttpRequest", text)
            assert match is not None
            add("SEC023", _line_of(text, match.start()), "outbound update check is not opt-in")
    lines(
        re.compile(r"getLogger\s*\(\s*\)\s*\.\s*(?:info|warning|severe|log)\s*\([^;]*(?:password|passwd|token|session|secret)", re.IGNORECASE),
        "SEC024",
    )
    lines(re.compile(r"Class\.forName\s*\([^)]*(?:getConfig|getString)|\.loadClass\s*\([^)]*(?:getConfig|getString)"), "SEC025")
    if re.search(r"PlaceholderAPI\s*\.\s*setPlaceholders|PlaceholderResolver", text) and "Placeholder.unparsed" not in text:
        match = re.search(r"PlaceholderAPI\s*\.\s*setPlaceholders|PlaceholderResolver", text)
        assert match is not None
        add("SEC026", _line_of(text, match.start()), "third-party placeholders are parsed without unparsed/sanitization")
    for name, line, _body_start, body in _methods(text):
        if name == "onTabComplete" and re.search(r"args\s*\[", body) and not re.search(
            r"startsWith\s*\(|equalsIgnoreCase\s*\(|allowlist|ALLOWED|sanitize|validate|filter\s*\(", body
        ):
            add("SEC027", line, "tab completion uses raw input without validation")
    if "PlayerCommandPreprocessEvent" in text and re.search(r"event\s*\.\s*getMessage\s*\(\s*\)", text):
        if re.search(r"dispatchCommand\s*\(|Runtime\s*\.\s*getRuntime|new\s+ProcessBuilder", text) and not re.search(
            r"allowlist|ALLOWED|validate|startsWith\s*\(", text
        ):
            add("SEC029", _line_of(text, text.index("PlayerCommandPreprocessEvent")), "raw PlayerCommandPreprocessEvent message reaches a command/exec sink")
    lines(re.compile(r"hasPermission\s*\(\s*\"\*\""), "SEC030")
    return out


_METHOD_RE = re.compile(
    r"(?:^|\n)[ \t]*(?:(?:public|private|protected)[ \t]+)?"
    r"(?:static[ \t]+)?(?:final[ \t]+)?(?:synchronized[ \t]+)?"
    r"[A-Za-z_$][\w$<>\[\],.?\s]*[ \t]+([A-Za-z_$][\w$]*)[ \t]*\([^;{}]*\)[ \t]*"
    r"(?:throws[^{;]+)?\{"
)


def _methods(text: str) -> list[tuple[str, int, int, str]]:
    """Return (name, name_line, body_start, body) for each brace-matched method."""
    out: list[tuple[str, int, int, str]] = []
    for match in _METHOD_RE.finditer(text):
        body_start = match.end() - 1
        depth = 0
        for index in range(body_start, len(text)):
            char = text[index]
            if char == "{":
                depth += 1
            elif char == "}":
                depth -= 1
                if depth == 0:
                    out.append((match.group(1), _line_of(text, match.start(1)), body_start, text[body_start : index + 1]))
                    break
    return out


def _loop_bodies(text: str, span: int = 900) -> list[tuple[int, str]]:
    """Return (header_line, following_body_text) for for/while headers."""
    return [
        (_line_of(text, match.start()), text[match.end() : match.end() + span])
        for match in re.finditer(r"\b(?:for|while)\s*\([^)]*\)\s*\{", text)
    ]


def _call_arguments(text: str, start: int) -> str:
    """Return the text inside a call whose opening parenthesis ends at start."""
    depth = 1
    quote: str | None = None
    index = start
    while index < len(text):
        char = text[index]
        if quote:
            if char == "\\":
                index += 2
                continue
            if char == quote:
                quote = None
        elif char in ('"', "'"):
            quote = char
        elif char == "(":
            depth += 1
        elif char == ")":
            depth -= 1
            if depth == 0:
                return text[start:index]
        index += 1
    return text[start:]


def _split_top_level(text: str) -> list[str]:
    parts: list[str] = []
    start = 0
    depth = 0
    quote: str | None = None
    index = 0
    while index < len(text):
        char = text[index]
        if quote:
            if char == "\\":
                index += 2
                continue
            if char == quote:
                quote = None
        elif char in ('"', "'"):
            quote = char
        elif char in "([{":
            depth += 1
        elif char in ")]}":
            depth -= 1
        elif char == "," and depth == 0:
            parts.append(text[start:index])
            start = index + 1
        index += 1
    parts.append(text[start:])
    return [part.strip() for part in parts if part.strip()]


def _scan_color(root: Path, path: Path, text: str) -> list[Finding]:
    rel = _rel(path, root)
    out: list[Finding] = []
    source_lines = text.splitlines()

    def add(rule: str, line: int, message: str | None = None) -> None:
        if any(item.rule == rule and item.line == line for item in out):
            return
        snippet = _snippet(source_lines[line - 1]) if 0 < line <= len(source_lines) else ""
        out.append(_finding(rule, rel, line, message, snippet))

    def lines(regex: re.Pattern[str], rule: str) -> None:
        for index, line in enumerate(source_lines, start=1):
            if regex.search(line):
                add(rule, index)

    lines(re.compile(r"\bChatColor\s*\."), "COLOR001")
    lines(re.compile(r"&#[0-9a-fA-F]{3,8}|§[xX]"), "COLOR002")
    mm_calls = _minimessage_untrusted_calls(text)
    for line, _snippet_text, args in mm_calls:
        add("COLOR005", line, "player input is concatenated into MiniMessage; use Placeholder.unparsed")
        add("COLOR007", line, "player input is parsed as MiniMessage")
        if not re.search(r"stripClick|stripHover|stripInsertion|sanitize|escapeTags", args):
            add("COLOR008", line, "player-controlled MiniMessage can inject click/hover/insertion tags")
    lines(
        re.compile(r"Placeholder\s*\.\s*component\s*\([^;]*(?:args\[|getMessage\s*\(|getInput\s*\(|readLine\s*\()"),
        "COLOR006",
    )
    lines(
        re.compile(
            r"getLogger\s*\(\s*\)\s*\.\s*(?:info|warning|severe)\s*\([^;]*(?:§|ChatColor|&[0-9a-fk-or])",
            re.IGNORECASE,
        ),
        "COLOR010",
    )
    lines(
        re.compile(r"(?:\.title\s*\(|\.subtitle\s*\(|showTitle\s*\(|sendTitle\s*\()[^;]*(?:§|ChatColor|&[0-9a-fk-or])"),
        "COLOR011",
    )
    lines(
        re.compile(r"\.setDisplayName\s*\(\s*\"|\.setLore\s*\(\s*(?:Arrays\.asList\s*\(|List\.of\s*\()?\s*\""),
        "COLOR012",
    )
    return out


def _scan_gui(root: Path, path: Path, text: str) -> list[Finding]:
    rel = _rel(path, root)
    out: list[Finding] = []
    source_lines = text.splitlines()

    def add(rule: str, line: int, message: str) -> None:
        snippet = _snippet(source_lines[line - 1]) if 0 < line <= len(source_lines) else ""
        out.append(_finding(rule, rel, line, message, snippet))

    for match in re.finditer(r"createInventory\s*\(", text):
        args_text = _call_arguments(text, match.end())
        args = _split_top_level(args_text)
        line = _line_of(text, match.start())
        if args and args[0].strip() == "null":
            add("GUI001", line, "createInventory called with a null holder; menu identity is lost")
        if len(args) < 3 or (len(args) >= 3 and re.match(r'^"', args[2].strip())):
            add("GUI015", line, "createInventory must use an Adventure Component title, not a missing or legacy String title")

    for match in re.finditer(
        r"getTitle\s*\(\s*\)\s*\.\s*equals\s*\(|equals\s*\([^)]*getTitle\s*\(\s*\)", text
    ):
        add("GUI001", _line_of(text, match.start()), "menu identity inferred by comparing title strings; use a custom InventoryHolder")

    for match in re.finditer(r"new\s+NamespacedKey\s*\(", text):
        line_no = _line_of(text, match.start())
        line_text = source_lines[line_no - 1] if line_no <= len(source_lines) else ""
        if "static final" not in line_text:
            add("GUI006", line_no, "NamespacedKey is created inline instead of cached as static final")

    for name, line, body_start, body in _methods(text):
        signature = text[max(0, body_start - 400) : body_start]
        if "InventoryClickEvent" in signature:
            cancel = bool(
                re.search(
                    r"setCancelled\s*\(\s*true\s*\)|setResult\s*\(\s*(?:Event\.)?Result\.DENY",
                    body,
                )
            )
            if not cancel:
                add("GUI002", line, f"click handler {name} never cancels InventoryClickEvent")
            if not re.search(
                r"getClickedInventory\s*\(|getTopInventory\s*\(|getInventory\s*\(\)\s*\.\s*equals",
                body,
            ):
                add("GUI004", line, f"click handler {name} never checks which inventory was clicked")
            if not re.search(r"getPersistentDataContainer|PersistentDataType", text) and re.search(
                r"getCurrentItem\s*\(|getRawSlot\s*\(|getSlot\s*\(", body
            ):
                add("GUI005", line, f"click handler {name} dispatches on slot/item without PDC action keys")
            mutates = bool(re.search(r"\.(?:setItem|addItem|removeItem|setAmount)\s*\(", body))
            if mutates and not re.search(
                r"lastClick|clickCooldown|cooldownMap|debounce|nanoTime|currentTimeMillis", text
            ):
                add("GUI007", line, f"click handler {name} mutates items without a debounce guard")
            if mutates and not re.search(
                r"synchronized|containsAtLeast|recheck|atomic|validateTransaction|removeItem\s*\(", body
            ):
                add("GUI012", line, f"click handler {name} mutates items without an atomic re-check (dupe risk)")
            if (mutates or "getCursor(" in body) and not re.search(
                r"isShiftClick\s*\(|getClickType\s*\(", body
            ) and not cancel:
                add("GUI008", line, f"click handler {name} mutates items without a shift-click guard")
            if re.search(
                r"getDisplayName\s*\(\s*\)\s*\.\s*equals|getLore\s*\(\s*\)\s*\.\s*equals", body
            ):
                add("GUI017", line, f"click handler {name} identifies items by display name or lore instead of PDC")
            if "getCurrentItem(" in body and "getHolder()" not in body:
                add("PERF018", line, f"click handler {name} reads the item before checking the inventory holder")
        if "InventoryDragEvent" in signature:
            if not re.search(
                r"setCancelled\s*\(\s*true\s*\)|setResult\s*\(\s*(?:Event\.)?Result\.DENY",
                body,
            ):
                add("GUI003", line, f"drag handler {name} never cancels InventoryDragEvent")

    match = re.search(
        r"(?:runTaskAsynchronously|supplyAsync|thenAccept|thenApply|CompletableFuture)[^;{}]{0,400}?openInventory\s*\(",
        text,
        re.DOTALL,
    )
    if match:
        add("GUI014", _line_of(text, match.start()), "inventory opened from an asynchronous continuation")

    for match in re.finditer(r"\.\s*get\s*\(\s*(?:page|pageIndex|currentPage|pageNum)\b", text):
        if not re.search(
            r"Math\.(?:max|min|floorMod)\s*\(|\bclamp\s*\(|%\s*pageCount|%\s*pageSize", text
        ):
            add("GUI019", _line_of(text, match.start()), "pagination indexes a page directly without clamping to bounds")
    return out


def _scan_performance(root: Path, path: Path, text: str) -> list[Finding]:
    rel = _rel(path, root)
    out: list[Finding] = []
    source_lines = text.splitlines()

    def add(rule: str, line: int, message: str) -> None:
        snippet = _snippet(source_lines[line - 1]) if 0 < line <= len(source_lines) else ""
        out.append(_finding(rule, rel, line, message, snippet))

    for match in re.finditer(
        r"\bstatic\s+(?:final\s+)?(?:volatile\s+)?(?:[\w.$<>\[\]]+\s+)*"
        r"(?:Player|Entity|World|Chunk)\s+[A-Za-z_$][\w$]*\s*(?:=|;)",
        text,
    ):
        add("PERF001", _line_of(text, match.start()), "static reference to a Player/Entity/World/Chunk prevents garbage collection")

    for match in re.finditer(r"\.getChunkAt\s*\(", text):
        add("PERF002", _line_of(text, match.start()), "synchronous chunk load; use getChunkAtAsync")

    for name, line, body_start, body in _methods(text):
        signature = text[max(0, body_start - 300) : body_start]
        is_lifecycle_or_event = name == "onEnable" or "@EventHandler" in signature
        if is_lifecycle_or_event and re.search(
            r"DriverManager\.getConnection\s*\(|Files\.(?:read|write)|new\s+URL\s*\(|HttpClient[^;]*\.send\s*\(",
            body,
        ):
            add("PERF003", line, f"{name} performs blocking file/DB/HTTP work on the tick thread")

        if "@EventHandler" in signature and not re.search(r"ignoreCancelled\s*=\s*true", signature):
            event_type = re.search(
                r"\b(PlayerMoveEvent|BlockBreakEvent|PlayerInteractEvent|InventoryClickEvent|"
                r"EntityDamageByEntityEvent|BlockPlaceEvent|InventoryDragEvent)\b",
                signature,
            )
            if event_type and not re.search(r"setCancelled\s*\(\s*true\s*\)", body):
                add("PERF005", line, f"{name} handles a cancellable event without ignoreCancelled = true")

        if re.search(r"priority\s*=\s*(?:EventPriority\.)?MONITOR", signature) and re.search(
            r"set(?:Cancelled|Result|DropItem|Damage|Exp|JoinMessage|QuitMessage|Amount|Velocity|Health)\s*\(",
            body,
        ):
            add("PERF006", line, f"{name} mutates the event inside a MONITOR handler")

    for header_line, body in _loop_bodies(text):
        if re.search(r"\w+\s*\+=\s*[^;\n]*\"", body):
            add("PERF008", header_line, "string concatenation allocates inside a loop")

    for match in re.finditer(
        r"Executors\s*\.\s*newCachedThreadPool\s*\(|new\s+(?:LinkedBlockingQueue|LinkedBlockingDeque|PriorityBlockingQueue)\s*\(\s*\)",
        text,
    ):
        add("PERF009", _line_of(text, match.start()), "unbounded thread pool or queue")

    for match in re.finditer(r"DriverManager\.getConnection\s*\(", text):
        add("PERF010", _line_of(text, match.start()), "per-call DriverManager connection; use a shared HikariCP pool")

    for match in re.finditer(r"getNearbyEntities\s*\(\s*(\d+(?:\.\d+)?)", text):
        radius = float(match.group(1))
        if radius > 32:
            add("PERF012", _line_of(text, match.start()), f"getNearbyEntities radius {radius:g} is unbounded")

    for header_line, body in _loop_bodies(text):
        if re.search(r"(?:Bukkit\s*\.\s*)?getPlayer(?:Exact)?\s*\(", body):
            add("PERF013", header_line, "player lookup inside a loop")

    for match in re.finditer(
        r"getDisplayName\s*\(\s*\)\s*\.\s*equals|getLore\s*\(\s*\)\s*\.\s*equals", text
    ):
        add("PERF014", _line_of(text, match.start()), "item identity read from display name or lore instead of PDC")

    if re.search(r"MiniMessage[^;]*\.deserialize\s*\(", text) and (
        HOT_EVENT_RE.search(text) or _loop_bodies(text)
    ):
        match = re.search(r"MiniMessage[^;]*\.deserialize\s*\(", text)
        assert match is not None
        add("PERF016", _line_of(text, match.start()), "MiniMessage.deserialize in a hot path; cache the Component")

    async_block_read = re.compile(
        r"(?:runTaskAsynchronously|thenAccept|thenApply|supplyAsync)[^;]{0,300}?\.getBlockAt\s*\(",
        re.DOTALL,
    )
    for match in async_block_read.finditer(text):
        add("PERF017", _line_of(text, match.start()), "getBlockAt called from an async continuation")

    if re.search(r"Thread\s*\.\s*sleep\s*\(", text) and not re.search(
        r"runTaskAsynchronously|supplyAsync|CompletableFuture|ExecutorService|ScheduledExecutorService", text
    ):
        match = re.search(r"Thread\s*\.\s*sleep\s*\(", text)
        assert match is not None
        add("PERF020", _line_of(text, match.start()), "Thread.sleep without an async boundary")

    return out


def _method_body(text: str, match: re.Match[str]) -> str:
    """Return a brace-matched body for a method opening brace at match.end()-1."""
    body_start = match.end() - 1
    depth = 0
    for index in range(body_start, len(text)):
        char = text[index]
        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return text[body_start : index + 1]
    return text[body_start:]


def _scan_stability(root: Path, path: Path, text: str) -> list[Finding]:
    rel = _rel(path, root)
    out: list[Finding] = []
    source_lines = text.splitlines()

    def add(rule: str, line: int, message: str | None = None) -> None:
        snippet = _snippet(source_lines[line - 1]) if 0 < line <= len(source_lines) else ""
        out.append(_finding(rule, rel, line, message, snippet))

    cleanup_owner = re.search(
        r"HikariDataSource|HikariConfig|ExecutorService|ScheduledExecutorService|ThreadPoolExecutor"
        r"|runTaskTimer|scheduleSyncRepeatingTask|scheduleAtFixedRate",
        text,
    )
    if cleanup_owner:
        ondisable = re.search(r"\bvoid\s+onDisable\s*\([^)]*\)\s*\{", text)
        if ondisable is None:
            add("STAB001", _line_of(text, cleanup_owner.start()), "owned resource or repeating task has no onDisable teardown")
        else:
            body = _method_body(text, ondisable)
            if not re.search(r"\.close\s*\(|\.shutdown(?:Now)?\s*\(|\.cancel\s*\(|flush\s*\(", body):
                add("STAB001", _line_of(text, ondisable.start()), "onDisable does not close, cancel, or flush owned resources")

    config_read = re.search(
        r"getConfig\s*\(\s*\)\s*\.\s*get(?:String|Int|Boolean|Double|Long|StringList)\s*\(\s*\"[^\"]+\"\s*\)",
        text,
    )
    if config_read and not re.search(
        r"validate|requireNonNull|IllegalStateException|IllegalArgumentException|DEFAULT_|defaults", text
    ):
        add("STAB003", _line_of(text, config_read.start()), "config value read without a default or validation")

    reload_cmd = re.search(r"getCommand\s*\(\s*\"reload\"\s*\)|literal\s*\(\s*\"reload\"\s*\)", text)
    if reload_cmd and not re.search(r"unsupported|not supported|restart", text, re.IGNORECASE):
        add("STAB004", _line_of(text, reload_cmd.start()), "/reload is exposed without an explicit restart-only policy")

    db_use = re.search(r"getConnection\s*\(|HikariDataSource|executeQuery\s*\(|executeUpdate\s*\(", text)
    if db_use and not re.search(
        r"schema_version|schemaVersion|user_version|migration|migrate|flyway|liquibase", text, re.IGNORECASE
    ):
        add("STAB005", _line_of(text, db_use.start()), "database access without a schema version or migration path")

    if "HttpClient.newHttpClient()" in text and "connectTimeout" not in text:
        match = re.search(r"HttpClient\s*\.\s*newHttpClient\s*\(\s*\)", text)
        assert match is not None
        add("STAB007", _line_of(text, match.start()), "HTTP client without a connect timeout")

    for match in re.finditer(r"catch\s*\([^)]*\)\s*\{\s*\}", text):
        add("STAB012", _line_of(text, match.start()), "exception swallowed by an empty catch block")

    for match in re.finditer(r"\bSystem\s*\.\s*exit\s*\(", text):
        add("STAB013", _line_of(text, match.start()), "System.exit would kill the whole server")

    for match in re.finditer(r"new\s+IllegalStateException\s*\(\s*\)", text):
        add("STAB014", _line_of(text, match.start()), "IllegalStateException has no message with plugin context")

    return out


def _scan_architecture(root: Path, path: Path, text: str) -> list[Finding]:
    rel = _rel(path, root)
    out: list[Finding] = []
    source_lines = text.splitlines()

    def add(rule: str, line: int, message: str | None = None) -> None:
        snippet = _snippet(source_lines[line - 1]) if 0 < line <= len(source_lines) else ""
        out.append(_finding(rule, rel, line, message, snippet))

    if len(source_lines) > 800:
        add("ARCH001", 1, f"class is {len(source_lines)} lines; split by feature")

    if re.search(r"registerEvents\s*\(", text) and not re.search(r"\bvoid\s+onDisable\s*\(", text):
        match = re.search(r"registerEvents\s*\(", text)
        assert match is not None
        add("ARCH007", _line_of(text, match.start()), "listener registered with no onDisable cleanup")

    command_reg = re.search(
        r"getCommand\s*\(\s*\"[^\"]+\"\s*\)\s*\.\s*setExecutor\s*\(", text
    )
    if command_reg:
        add("ARCH014", _line_of(text, command_reg.start()), "getCommand result dereferenced without a null check")

    if "Executors.newFixedThreadPool(" in text and not re.search(
        r"\.shutdown\s*\(|\.shutdownNow\s*\(", text
    ):
        match = re.search(r"Executors\s*\.\s*newFixedThreadPool\s*\(", text)
        assert match is not None
        add("ARCH015", _line_of(text, match.start()), "fixed thread pool is never shut down")

    return out


def _scan_architecture_project(root: Path, texts: dict[Path, str]) -> list[Finding]:
    """Duplicate command registration and build-file checks need the whole project."""
    out: list[Finding] = []
    registrations: dict[str, list[tuple[Path, int]]] = {}
    for path, text in texts.items():
        for match in re.finditer(r"getCommand\s*\(\s*\"([^\"]+)\"\s*\)", text):
            registrations.setdefault(match.group(1), []).append((path, _line_of(text, match.start())))
    for name, sites in registrations.items():
        if len(sites) < 2:
            continue
        path, line = sites[1]
        snippet = _snippet(texts[path].splitlines()[line - 1])
        out.append(
            _finding("ARCH009", _rel(path, root), line, f"command '{name}' resolved {len(sites)} times; register it once", snippet)
        )

    for path in sorted(root.rglob("pom.xml")) + sorted(root.rglob("build.gradle*")):
        text = path.read_text(encoding="utf-8", errors="replace")
        rel = _rel(path, root)
        for match in re.finditer(r"<dependency>[\s\S]*?</dependency>", text):
            block = match.group(0)
            if "paper-api" not in block:
                continue
            if not re.search(r"<scope>\s*(?:provided|compileOnly)\s*</scope>", block):
                line = _line_of(text, match.start())
                out.append(_finding("ARCH003", rel, line, "Paper API dependency is not compileOnly/provided", _snippet(text.splitlines()[line - 1])))
        for match in re.finditer(r"<maven\.compiler\.(?:release|source|target)>\s*(?:1\.)?(\d+)\s*</", text):
            if int(match.group(1)) < 21:
                line = _line_of(text, match.start())
                out.append(_finding("ARCH005", rel, line, "Java target is below 21", _snippet(text.splitlines()[line - 1])))
        for match in re.finditer(r"sourceCompatibility\s*=\s*['\"]?(?:1\.)?(\d+)", text):
            if int(match.group(1)) < 21:
                line = _line_of(text, match.start())
                out.append(_finding("ARCH005", rel, line, "Java target is below 21", _snippet(text.splitlines()[line - 1])))
    return out


def _scan_security_project(root: Path, texts: dict[Path, str]) -> list[Finding]:
    """Descriptor command permissions must be enforced in Java source."""
    java_text = "\n".join(texts.values())
    out: list[Finding] = []
    for path in _descriptor_files(root):
        text = path.read_text(encoding="utf-8", errors="replace")
        rel = _rel(path, root)
        lines = text.splitlines()
        for index, line in enumerate(lines):
            stripped = line.strip()
            if not stripped.startswith("permission:"):
                continue
            node = stripped.split(":", 1)[1].split("#", 1)[0].strip().strip("'\"")
            if not node:
                continue
            if re.search(r"hasPermission\s*\([^)]*[\"']" + re.escape(node) + r"[\"']", java_text):
                continue
            if re.search(r"\bisOp\s*\(", java_text):
                continue
            out.append(
                _finding("SEC001", rel, index + 1, f"command permission '{node}' is declared but never checked in Java source")
            )
    return out


def scan_plugin(root: Path) -> list[Finding]:
    """Scan one plugin folder. Raises FileNotFoundError when root is not a directory."""
    root = Path(root)
    if not root.is_dir():
        raise FileNotFoundError(str(root))

    findings: list[Finding] = list(scan_descriptors(root))
    texts: dict[Path, str] = {}
    for path in _source_files(root):
        text = path.read_text(encoding="utf-8", errors="replace")
        texts[path] = text
        findings.extend(_scan_folia(root, path, text))
        findings.extend(_scan_security(root, path, text))
        findings.extend(_scan_color(root, path, text))
        findings.extend(_scan_gui(root, path, text))
        findings.extend(_scan_performance(root, path, text))
        findings.extend(_scan_stability(root, path, text))
        findings.extend(_scan_architecture(root, path, text))

    findings.extend(_scan_architecture_project(root, texts))
    findings.extend(_scan_security_project(root, texts))
    findings.sort(key=lambda item: (item.file, item.line, item.rule))
    return findings


def summarize(findings: Iterable[Finding], target: str | Path) -> dict[str, object]:
    """Build the stable report shape used by the CLI and the JSON contract."""
    items = sorted(findings, key=lambda item: (item.file, item.line, item.rule))
    counts: dict[str, int] = {}
    for finding in items:
        counts[finding.rule] = counts.get(finding.rule, 0) + 1
    return {
        "target": str(target),
        "heuristic": True,
        "finding_count": len(items),
        "rule_counts": dict(sorted(counts.items())),
        # `safe_fix` is kept as a legacy alias for `suggested_fix`; it is a
        # suggestion for manual review, not a guarantee of safe transformation.
        "findings": [
            {**asdict(item), "safe_fix": item.suggested_fix}
            for item in items
        ],
        "disclaimer": (
            "Heuristic static analysis only. Findings are not runtime proof of Folia "
            "safety, thread safety, or security."
        ),
    }


_SEVERITY_RANK = {name: index for index, name in enumerate(SEVERITY_ORDER)}


def _finding_sort_key(item: dict[str, object]) -> tuple[str, int, str]:
    return (str(item["file"]), int(item["line"]), str(item["rule"]))


def to_markdown(report: dict[str, object]) -> str:
    """Render a summary dict as Markdown. Always states the heuristic limit."""
    findings = list(report.get("findings") or [])
    lines: list[str] = [
        "# SkillCraft static analysis (heuristic)",
        "",
        f"Target: `{report.get('target', '')}`",
        "",
        f"Findings: **{report.get('finding_count', 0)}**",
        "",
        "> Static scanning is not runtime proof. A clean report does not prove Folia "
        "safety, thread safety, or security; verify on a live Folia server.",
        "",
    ]
    if not findings:
        lines.append("No static findings matched the analyzer rules.")
        lines.append("")
        return "\n".join(lines)

    counts = report.get("rule_counts") or {}
    lines.extend(["## Summary", "", "| Rule | Severity | Family | Count |", "| --- | --- | --- | --- |"])
    for rule, count in sorted(counts.items(), key=lambda pair: str(pair[0])):
        meta = RULES.get(str(rule), {})
        lines.append(f"| `{rule}` | {meta.get('severity', '')} | {meta.get('family', '')} | {count} |")
    lines.append("")
    lines.extend(["## Findings", ""])

    for item in sorted(findings, key=_finding_sort_key):
        rule = str(item["rule"])
        meta = RULES.get(rule, {})
        lines.append(f"### {rule} — {item.get('title') or meta.get('title', '')}")
        lines.append("")
        lines.append(f"`{item['file']}:{item['line']}` — severity **{item['severity']}**")
        lines.append("")
        snippet = str(item.get("snippet") or "").strip()
        if snippet:
            lines.extend(["```java", snippet, "```", ""])
        lines.append(f"- Message: {item.get('message', '')}")
        lines.append(f"- Fix: {item.get('fix') or item.get('remediation', '')}")
        lines.append(f"- Automated: {'yes' if item.get('automated') else 'no'}")
        if item.get("suggested_fix"):
            lines.append(f"- Suggested transform: `{item['suggested_fix']}`")
        lines.append("")
    return "\n".join(lines)


# --- suggested regex transforms --------------------------------------------
# Only these three regex rewrites are suggested. They are not behaviour-
# preserving; review before applying. Everything else is a manual edit.

_CHATCOLOR_TAGS = {
    "BLACK": "black", "DARK_BLUE": "dark_blue", "DARK_GREEN": "dark_green",
    "DARK_AQUA": "dark_aqua", "DARK_RED": "dark_red", "DARK_PURPLE": "dark_purple",
    "GOLD": "gold", "GRAY": "gray", "DARK_GRAY": "dark_gray", "BLUE": "blue",
    "GREEN": "green", "AQUA": "aqua", "RED": "red", "LIGHT_PURPLE": "light_purple",
    "YELLOW": "yellow", "WHITE": "white", "BOLD": "bold", "ITALIC": "italic",
    "UNDERLINE": "underlined", "STRIKETHROUGH": "strikethrough",
}


def fix_teleport(text: str) -> tuple[str, int]:
    """`teleport(...)` -> `teleportAsync(...)`. Returns (text, replacements)."""
    return re.subn(r"\.teleport\s*\(", ".teleportAsync(", text)


def fix_chunk_load(text: str) -> tuple[str, int]:
    """`getChunkAt(` -> `getChunkAtAsync(`. Returns (text, replacements)."""
    return re.subn(r"\.getChunkAt\s*\(", ".getChunkAtAsync(", text)


def fix_chatcolor(text: str) -> tuple[str, int]:
    """ChatColor constant -> MiniMessage tag skeleton. Returns (text, replacements)."""
    count = 0

    def inline(match: re.Match[str]) -> str:
        nonlocal count
        constant = match.group(1)
        tag = _CHATCOLOR_TAGS.get(constant)
        if tag is None:
            return match.group(0)
        count += 1
        return f"<{tag}>{match.group(2)}</{tag}>"

    text = re.sub(
        r"ChatColor\s*\.\s*([A-Z_]+)\s*\+\s*(\"(?:[^\"\\]|\\.)*\")", inline, text
    )

    def bare(match: re.Match[str]) -> str:
        nonlocal count
        tag = _CHATCOLOR_TAGS.get(match.group(1))
        if tag is None:
            return match.group(0)
        count += 1
        return f"<{tag}>"

    text = re.sub(r"ChatColor\s*\.\s*([A-Z_]+)\b", bare, text)
    text = re.sub(r"ChatColor\s*\.\s*RESET\b", "</reset>", text)
    return text, count


SAFE_FIXES = (
    ("teleport() -> teleportAsync()", fix_teleport),
    ("ChatColor -> MiniMessage", fix_chatcolor),
    ("getChunkAt() -> getChunkAtAsync()", fix_chunk_load),
)


def apply_safe_fixes(root: Path, write: bool) -> list[str]:
    """Run the three regex transforms. Returns unified diffs; writes only if asked."""
    root = Path(root)
    changes: list[tuple[Path, str, str]] = []
    diffs: list[str] = []
    for path in _source_files(root):
        original = path.read_text(encoding="utf-8", errors="replace")
        updated = original
        for _label, transform in SAFE_FIXES:
            updated, _count = transform(updated)
        if updated == original:
            continue
        rel = _rel(path, root)
        diff = difflib.unified_diff(
            original.splitlines(keepends=True),
            updated.splitlines(keepends=True),
            fromfile=f"a/{rel}",
            tofile=f"b/{rel}",
        )
        diffs.append("".join(diff))
        changes.append((path, rel, updated))
    if write and changes:
        for _path, rel, _updated in changes:
            print(f"modifying: {rel}")
        for path, _rel_path, updated in changes:
            path.write_text(updated, encoding="utf-8", newline="\n")
    return diffs


# --- CLI ------------------------------------------------------------------


def _select(
    findings: list[Finding],
    categories: list[str] | None,
    severity: str | None,
) -> list[Finding]:
    selected = findings
    if categories:
        wanted = {name.lower() for name in categories}
        selected = [item for item in selected if str(RULES[item.rule]["family"]).lower() in wanted]
    if severity:
        floor = _SEVERITY_RANK.get(severity.lower())
        if floor is not None:
            selected = [item for item in selected if _SEVERITY_RANK.get(item.severity, 99) <= floor]
    return selected


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="analyze.py",
        description=(
            "Heuristic static analysis for Bukkit/Paper/Spigot/Folia plugin folders. "
            "Exit 0 clean, 1 findings, 2 tool error."
        ),
    )
    parser.add_argument("target", nargs="?", default=".", help="plugin folder to scan")
    parser.add_argument("--format", choices=("json", "markdown"), default=None)
    parser.add_argument("--output", default=None, help="write the report to a file")
    parser.add_argument("--json", action="store_true", help="JSON report on stdout")
    parser.add_argument("--markdown", action="store_true", help="Markdown report on stdout")
    parser.add_argument("--summary", action="store_true", help="print rule counts only")
    parser.add_argument(
        "--category",
        action="append",
        type=str.lower,
        choices=FAMILIES,
        help="limit to a rule family, case-insensitive (repeatable)",
    )
    parser.add_argument(
        "--severity",
        choices=tuple(SEVERITY_ORDER),
        help="only report this severity and above",
    )
    parser.add_argument(
        "--fix",
        action="store_true",
        help="print suggested regex rewrite diff (review before applying)",
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="write suggested regex rewrites (requires --unsafe-regex)",
    )
    parser.add_argument(
        "--unsafe-regex",
        action="store_true",
        help="acknowledge suggested regex rewrites can change behaviour",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    root = Path(args.target).expanduser()
    if not root.exists() or not root.is_dir():
        print(f"error: plugin folder not found: {root}", file=sys.stderr)
        return 2

    try:
        findings = scan_plugin(root)
    except FileNotFoundError:
        print(f"error: plugin folder not found: {root}", file=sys.stderr)
        return 2
    except OSError as error:
        print(f"error: cannot read {root}: {error}", file=sys.stderr)
        return 2

    if args.apply and not args.fix:
        print("error: --apply requires --fix", file=sys.stderr)
        return 2

    if args.fix:
        if args.apply and not args.unsafe_regex:
            print(
                "error: --fix --apply requires --unsafe-regex; "
                "review the diff first, then re-run with --unsafe-regex",
                file=sys.stderr,
            )
            return 2
        print(
            "SUGGESTED REGEX REWRITE — review before applying; "
            "return types and control flow can change."
        )
        diffs = apply_safe_fixes(root, write=bool(args.apply))
        if not diffs:
            print("no suggested fixes available")
            return 0
        print("\n".join(diffs))
        if not args.apply:
            print(
                "dry run: re-run with --apply --unsafe-regex to write these changes",
                file=sys.stderr,
            )
        return 0

    selected = _select(findings, args.category, args.severity)
    report = summarize(selected, root)

    if args.summary:
        counts = report["rule_counts"]
        parts = [f"{rule}={count}" for rule, count in counts.items()]  # type: ignore[union-attr]
        print(f"findings={report['finding_count']} " + " ".join(parts))
        return 1 if report["finding_count"] else 0

    as_json = args.json or args.format == "json"
    text = json.dumps(report, indent=2, sort_keys=False) if as_json else to_markdown(report)

    if args.output:
        Path(args.output).write_text(text + "\n", encoding="utf-8", newline="\n")
    else:
        print(text)

    return 1 if report["finding_count"] else 0


if __name__ == "__main__":
    raise SystemExit(main())

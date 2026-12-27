# Architecture patterns

Reference for `ARCH001`-`ARCH016`. Detection summary: `python scripts/analyze.py <dir> --category ARCH`. `[A]` rules have analyzer detectors; `[M]` rules require manual review.

## Rule index

<!-- RULEBOOK:ARCH:START -->
| ID | Sev | Title | Fix | Flag |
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

## Package-by-feature layout (ARCH001, ARCH007)

```
dev.example.plugin/
  ExamplePlugin.java
  config/PluginConfig.java
  message/MessageService.java
  home/HomeService.java
  home/HomeCommand.java
  home/HomeListener.java
  scheduler/SchedulerFacade.java
```

Features own commands, listeners, and services together. Shared wiring lives only in the main class. A god class is split by feature boundary, not alphabetically.

## Wiring and lifecycle (ARCH002, ARCH003, ARCH004, ARCH006, ARCH009, ARCH016)

Before:

```java
public final class ExamplePlugin extends JavaPlugin {
    private static ExamplePlugin instance;
    public static ExamplePlugin getInstance() { return instance; }
    @Override public void onEnable() {
        instance = this;
        saveDefaultConfig();
        getLogger().info(getConfig().getString("startup-message"));
        new HikariDataSource(); // inline dependency
    }
}
```

After: services get their dependencies in constructors, config is loaded once into an immutable snapshot, and teardown closes everything it opened.

```java
public final class ExamplePlugin extends JavaPlugin {
    private SchedulerFacade scheduler;
    @Override public void onEnable() {
        scheduler = new SchedulerFacade(this);
        PluginConfig config = PluginConfig.load(getConfig());
        getLogger().info(config.startupMessage());
    }
    @Override public void onDisable() {
        if (scheduler != null) scheduler.shutdown();
    }
}
```

## Listeners and commands (ARCH005, ARCH008, ARCH014, ARCH015)

- Register in `onEnable` through a single registration method; unregister in `onDisable` with `HandlerList.unregisterAll(this)`.
- Add `ignoreCancelled = true` when the handler should not process events another plugin already cancelled.
- Command bodies stay thin: parse input, check permission, call a service.
- No file, database, HTTP, or sleep calls inside event handlers. Queue work and hand it to an async scheduler region-aware task.

## Descriptor checks (ARCH005, ARCH011, ARCH012, ARCH013)

- `api-version` must match the Paper/Spigot build target in `pom.xml`/`build.gradle`.
- `main:` must be the fully qualified plugin class.
- Every command appears once. Paper plugins declare commands in the descriptor (or Brigadier registration), not both duplicated.
- Every command carries `permission:`; this interacts with `SEC007`.

## Manual-only rules (ARCH001, ARCH007, ARCH010)

- ARCH001: count source lines per class; over 800 means split. The analyzer does not run this check.
- ARCH007: layout review; only flag package-by-layer when the folders are `commands/`, `listeners/`, `managers/` with unrelated features mixed together.
- ARCH010: hardcoded user-facing strings must be reviewed in context; `[M]` because some literal strings are protocol keys or command names.

## See also

- `references/migration-patterns.md` — SchedulerFacade placement and lifetime
- `references/security-checklist.md` — SEC rules
- `references/performance-playbook.md` — moving hot work off the main thread
- `references/stability-checklist.md` — teardown and failure handling

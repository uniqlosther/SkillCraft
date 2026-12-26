# Architecture patterns

Reference for `ARCH001`-`ARCH016`. Detection summary: `python scripts/analyze.py <dir> --category ARCH`. `[A]` rules have analyzer detectors; `[M]` rules require manual review.

## Rule index

| Rule | Sev | Detects | Fix | Flag |
|---|---|---|---|---|
| ARCH001 | medium | God class over 800 lines | Split by feature; keep lifecycle in the plugin main. | [M] |
| ARCH002 | high | Work in `onEnable` that blocks or belongs in runtime code | Keep `onEnable` to wiring and state load; schedule runtime work. | [A] |
| ARCH003 | medium | Static singleton accessor (`getInstance()`) | Constructor-inject services; no global mutable handle. | [A] |
| ARCH004 | medium | `Bukkit.getPluginManager()` service lookup inside business logic | Pass the dependency in through the constructor. | [A] |
| ARCH005 | medium | Listener registered in `onEnable` without a matching unregister | Track and unregister in `onDisable`, or use `HandlerList.unregisterAll(this)`. | [A] |
| ARCH006 | low | Dependency constructed inline (`new HikariDataSource`, `HikariConfig`, `FileConfiguration`, JDBC connection) | Build it in one wiring method and inject it. | [A] |
| ARCH007 | low | Package-by-layer layout | Move to package-by-feature. | [M] |
| ARCH008 | medium | Command logic inside an event listener | Move shared action into a service method; call from command and listener. | [A] |
| ARCH009 | low | Config key read inline in logic | Load into a typed config object at startup. | [A] |
| ARCH010 | low | Hardcoded user-facing message | Use `messages.yml` through a message service. | [M] |
| ARCH011 | high | `plugin.yml`/`paper-plugin.yml` without `api-version` | Add the API version matching the build target. | [A] |
| ARCH012 | high | Descriptor without `main:` | Point `main:` at the plugin class (`paper-plugin.yml` uses `main`). | [A] |
| ARCH013 | medium | Duplicate command registration for the same command name | Register each command once; remove the duplicate from descriptor or code. | [A] |
| ARCH014 | medium | `@EventHandler` without `ignoreCancelled = true` on a cancellable event | Add `ignoreCancelled = true` unless cancelled events must be seen. | [A] |
| ARCH015 | high | Blocking I/O in an event handler | Move I/O off the main thread using the async scheduler and a bounded queue. | [A] |
| ARCH016 | medium | Owned resource without `onDisable` teardown | Close executors, schedulers, channels, and datasources in `onDisable`. | [A] |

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

# Stability checklist

Reference for `STAB001`-`STAB018`. Scan with `python scripts/analyze.py <dir> --category STAB`. The analyzer is heuristic; every hit is a lead to confirm by reading the code.

## Rule index

<!-- RULEBOOK:STAB:START -->
| ID | Sev | Title | Fix | Flag |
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

## Exception handling (STAB001, STAB002, STAB003)

Before:

```java
try {
    loadDatabase();
} catch (Throwable t) {
    // ignored
}
```

After:

```java
try {
    loadDatabase();
} catch (SQLException ex) {
    getLogger().log(Level.SEVERE, "Could not connect to the database; disabling plugin", ex);
    getServer().getPluginManager().disablePlugin(this);
    return;
}
```

Rules: log the exception object, never only `ex.getMessage()`; no `System.exit`; no empty catch; catch `Throwable` only in an outermost guard that logs and disables.

## Blocking and loops (STAB004, STAB005)

- `Thread.sleep` on the main thread is forbidden. Use `SchedulerFacade` delayed tasks, with delays of at least one tick.
- `while (true)` is valid only in a dedicated worker with a shutdown flag and a bounded queue. Prefer `while (running)`, `BlockingQueue.poll(timeout)`, and an interrupt handler.
- No unbounded loops on the main thread.

## Resources (STAB008, STAB009)

Use try-with-resources:

```java
try (Connection conn = dataSource.getConnection();
     PreparedStatement ps = conn.prepareStatement(sql)) {
    ps.setString(1, name);
    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            // map rows
        }
    }
}
```

Run the database work asynchronously via the scheduler and never block the tick thread (`PERF012`).

## Null and validity checks (STAB006, STAB015, STAB014)

- `getPlayer(...)` can return `null`; check before calling methods, then send an error.
- After any async delay, re-resolve the player by UUID and check `isOnline()` (`STAB013`). On Folia, also check `entity.isValid()` inside the owning region task.
- `Location#getWorld()` can be `null`; guard before teleport or block access.
- `ItemMeta` from `getItemMeta()` can be `null`; check before mutating and call `setItemMeta`.
- Config reads pass explicit defaults (`STAB007`).

## Lifecycle (STAB010, STAB011, STAB012, STAB016, STAB017, STAB018)

- Cancel owned tasks in `onDisable`; prefer explicit `BukkitTask` handles. `cancelTasks(plugin)` is broad; confirm scope if used.
- Keep descriptor version equal to the built artifact version.
- Do not support `/reload`; document restart. If state must survive configuration changes, persist it.
- Avoid casts from `getPlugin(...)` unless `instanceof` verified.
- A fatal initialization error logs and disables the plugin; it never leaves a half-started plugin behind.

```java
@Override
public void onDisable() {
    for (BukkitTask task : ownedTasks) {
        task.cancel();
    }
    ownedTasks.clear();
    if (dataSource != null) {
        dataSource.close();
    }
}
```

## Tests

- Unit-test parsers and bounds checks with JUnit.
- MockBukkit can cover event wiring and null paths; it is not Folia and cannot prove region safety.
- On a live Folia server, stop/start, reload config with restart, cancel commands with offline players, and inspect logs for exceptions.

## See also

- `references/security-checklist.md` — input, SQL, and auth
- `references/performance-playbook.md` — async database rules
- `references/migration-patterns.md` — entity validity on Folia
- `references/testing-playbook.md` — test boundaries

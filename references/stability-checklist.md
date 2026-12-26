# Stability checklist

Reference for `STAB001`-`STAB018`. Scan with `python scripts/analyze.py <dir> --category STAB`. The analyzer is heuristic; every hit is a lead to confirm by reading the code.

## Rule index

| Rule | Sev | Detects | Fix | Flag |
|---|---|---|---|---|
| STAB001 | high | Empty `catch` block | Log with context or handle; never silently swallow. | [A] |
| STAB002 | medium | Catching `Throwable` | Catch specific exceptions; catch `Throwable` only at a top-level boundary. | [A] |
| STAB003 | critical | `System.exit` in plugin code | Never exit the JVM; disable the plugin or throw a startup error. | [A] |
| STAB004 | high | `Thread.sleep` on the main thread | Schedule delayed work with the scheduler. | [A] |
| STAB005 | high | Unbounded `while (true)` loop | Add an exit condition and a bounded iteration count. | [A] |
| STAB006 | medium | Missing null check after player lookup | Check for `null` before use; report unknown player to the sender. | [A] |
| STAB007 | low | Config read without a default | Pass a default to every config getter. | [A] |
| STAB008 | high | JDBC resource not closed | Use try-with-resources for `Connection`, `Statement`, and `ResultSet`. | [A] |
| STAB009 | medium | Stream not closed | Use try-with-resources. | [A] |
| STAB010 | medium | Descriptor version mismatch | Keep `version` in sync with the build version. | [A] |
| STAB011 | medium | Scheduled task not cancelled on disable | Cancel stored tasks in `onDisable`. | [A] |
| STAB012 | low | Over-broad `cancelTasks` call | Cancel tasks owned by this plugin through stored handles, or confirm the scope. | [A] |
| STAB013 | high | Player used after an async delay | Re-resolve the player by UUID and check online/valid after delay. | [A] |
| STAB014 | medium | `ItemMeta` null dereference | Check the meta result for null before use. | [A] |
| STAB015 | medium | Null world from location | Check `getWorld() != null` before world operations. | [A] |
| STAB016 | medium | Unsupported plugin reload state | Do not support `/reload`; document a restart and rebuild state in `onEnable`. | [A] |
| STAB017 | low | `ClassCastException` risk on `getPlugin` | Check `instanceof` before casting a plugin reference. | [A] |
| STAB018 | high | Startup failure without disable | On a fatal startup error, log, disable the plugin and return instead of continuing half-initialized. | [A] |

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

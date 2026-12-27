# Performance playbook

Reference for `PERF001`-`PERF020`. Scan with `python scripts/analyze.py <dir> --category PERF`. Detection is heuristic; measure before and after with Spark.

## Rule index

<!-- RULEBOOK:PERF:START -->
| ID | Sev | Title | Fix | Flag |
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

## Measurement workflow

1. Capture a baseline. Run Spark on the test server, `/spark profiler start --timeout 60`, reproduce the load, then `/spark profiler stop`. Record the top self-time and tick-time figures.
2. Locate the hot path using the analyzer plus the profile. Do not optimize speculative loops.
3. Make one change.
4. Re-run the same load and profile.
5. Keep the change only when the numbers improve. Add a comment next to the changed method:

```java
// spark-measured: tick avg 18.4ms -> 11.1ms at 40 players; nearby-entity scan radius 32 -> 8
```

`PERF020` checks that optimization-touching changes carry a `spark-measured:` note or profile link. If the work is not measured, do not call it optimized.

## Hot-path rules of thumb

- Tick loops allocate nothing: no streams, no `String.format`, no `getLocation()` copies per entity.
- Cache per-tick lookups: online player map, config snapshot, block reads.
- Radius parameters come from config with documented bounds. Reject values above a ceiling.
- Database and HTTP work runs asynchronously on the owning scheduler thread; results touching entities go back through the region scheduler.
- Chunk work uses Paper's chunk ticket API, never synchronous loads in a task.

## Scheduler examples

Before:

```java
Bukkit.getScheduler().runTaskTimer(plugin, () -> {
    for (Player player : Bukkit.getOnlinePlayers()) {
        player.sendMessage(String.format("Ticks: %d", tick));
    }
    world.loadChunk(x, z);
}, 0L, 1L);
```

After: use `SchedulerFacade` for thread choice, a real cadence, and no chunk loads in a tick task. Batching a broadcast avoids the per-player loop.

```java
facade.runGlobalTimer(task -> {
    String line = "Ticks: " + tick;
    Bukkit.getServer().broadcast(net.kyori.adventure.text.Component.text(line));
}, 20L, 20L);
```

## Exclusions and false positives

- `String.format` in a command handler is not hot unless profiled.
- `getLocation()` once per command is normal; the rule targets repeated calls in loops.
- `PERF020` is a documentation check, not a speed measurement.
- `--fix` does not apply to performance rules.

## See also

- `references/migration-patterns.md` — scheduler facade and Folia thread routing
- `references/stability-checklist.md` — async safety
- `references/testing-playbook.md` — load testing and evidence

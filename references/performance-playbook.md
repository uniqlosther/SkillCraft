# Performance playbook

Reference for `PERF001`-`PERF020`. Scan with `python scripts/analyze.py <dir> --category PERF`. Detection is heuristic; measure before and after with Spark.

## Rule index

| Rule | Sev | Detects | Fix | Flag |
|---|---|---|---|---|
| PERF001 | high | Unbounded `getNearbyEntities` radius | Clamp radius and filter before iterating; cap results. | [A] |
| PERF002 | high | Chunk load per tick (`runTaskTimer` + `loadChunk`) | Keep chunks loaded through ticket API; never tick-load chunks. | [A] |
| PERF003 | medium | `getOnlinePlayers()` scan inside a loop | Build a lookup map once and index it. | [A] |
| PERF004 | low | String concatenation in a loop | Use `StringBuilder` or `String.join`. | [A] |
| PERF005 | low | `ItemStack.clone()` in a hot loop | Clone once outside the loop or reuse a template safely. | [A] |
| PERF006 | medium | One-tick repeating task for non-critical work | Increase the period to the real cadence. | [A] |
| PERF007 | low | Repeated `getLocation()` allocation | Cache the location in a local. | [A] |
| PERF008 | medium | Block state read in a loop | Read once, cache, or avoid block reads per entity. | [A] |
| PERF009 | low | Stream allocation in a hot path | Use plain loops in tick paths. | [A] |
| PERF010 | low | `UUID.randomUUID()` in a hot path | Precompute or use a cached id. | [A] |
| PERF011 | low | `String.format` in a hot path | Pre-size strings or format lazily on send. | [A] |
| PERF012 | high | Synchronous database query on the main thread | Run queries async through the scheduler; never block the tick thread. | [A] |
| PERF013 | medium | Unbounded static map cache | Add eviction (Caffeine or bounded map) with a max size and expiry. | [A] |
| PERF014 | medium | Large inventory fill without pagination | Page contents; 9-45 slots per page. | [A] |
| PERF015 | low | PersistentDataContainer re-read per access | Read once into a local or cache. | [A] |
| PERF016 | low | Repeated `getConfig()` calls | Store the config reference in a field. | [A] |
| PERF017 | low | Reflection over event handlers | Register handlers statically. | [A] |
| PERF018 | medium | Chunk entity scan without AABB | Use `world.getNearbyEntities(location, r, r, r)` with a small radius. | [A] |
| PERF019 | low | Broadcast inside a loop | Batch into one broadcast or send once. | [A] |
| PERF020 | medium | Optimization without Spark evidence | Attach `spark-measured:` numbers or a profile link. | [A] |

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

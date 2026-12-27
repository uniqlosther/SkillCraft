# Folia API cheatsheet

Reference for the `skillcraft` workflow. Sources: PaperMC docs `paper/dev/folia-support`, `paper/dev/api/scheduler`, `paper/dev/entity-teleport`, `folia/reference/overview`, and the Folia README. Quotes are copied from the fetched files; see `README.md` for URLs and fetch status.

## What Folia changes

- Folia splits loaded chunks into independently ticking regions. PaperMC: "Folia is a fork of Paper which adds regionized multithreading to the dedicated server." (`folia/index.mdx`)
- Each region ticks on a thread pool. PaperMC Folia README: "There is no main thread anymore, as each region effectively has its own 'main thread' that executes the entire tick loop."
- A ticking region owns write access to its region data. PaperMC: "a ticking region can ensure that only the current thread has write access to any data contained within the region" (`folia/admin/reference/overview.md`).

## Descriptor flag

PaperMC `paper/dev/folia-support`:

> Plugins can't run on Folia if you don't have this field in your paper-plugin.yml (or plugin.yml, respectively):
> `folia-supported: true`
>
> "Marking a plugin as supported on Folia is *not nearly enough* to support Folia."

Put the flag in `plugin.yml` or `paper-plugin.yml` only after the code findings are resolved. The analyzer reports `FOLIA001` while it is missing.

## Runtime platform detection

The required detection probe is the RegionizedServer class used by Folia and MineLib:

```java
static boolean isFolia() {
    try {
        Class.forName("io.papermc.paper.threadedregions.RegionizedServer");
        return true;
    } catch (ClassNotFoundException | LinkageError ignored) {
        return false;
    }
}
```

Why this probe and not only the Paper API helper:

- It compiles against Bukkit/Spigot APIs, so one jar runs on Spigot, Paper, and Folia.
- A direct import of `io.papermc.paper.threadedregions.*` throws `NoClassDefFoundError` on Spigot when the class is loaded. Keep Folia API references inside a branch guarded by `isFolia()`, or isolate them in a class that is only loaded after detection.
- Paper's documented check is `ServerBuildInfo.buildInfo().isBrandCompatible(Key.key("papermc", "folia"))`. Paper's own docs show it; use it only when you already compile against Paper API and do not need Spigot. The analyzer accepts either probe when it appears in a fallback class, but `Class.forName` is the portable choice.
- MineLib's `Platform` enum uses `Class.forName(className)` with the same RegionizedServer class name for its FOLIA constant.

## Scheduler selection

PaperMC `paper/dev/folia-support`:

- "In order to support Paper and Folia, you must use the correct scheduler."
- "If you use these schedulers when running Paper, they will be internally handled to provide the same functionality as if you were running Folia."

| Work | Folia API | Paper fallback | Notes |
| --- | --- | --- | --- |
| Anything not tied to a location or entity (reload config, global timers) | `server.getGlobalRegionScheduler()` | `Bukkit.getScheduler()` | One global region. |
| A block, chunk, or location | `server.getRegionScheduler()` | `Bukkit.getScheduler()` on the location's chunk owner thread via the standard sync scheduler | Do not use region scheduler for entity work. |
| An entity or player | `entity.getScheduler()` | `Bukkit.getScheduler()` plus `isValid()` checks | Follows the entity across regions. |
| Work independent of ticks (HTTP, file IO) | `server.getAsyncScheduler()` | `Bukkit.getScheduler().runTaskAsynchronously(...)` | Never touch world/entity state from this thread. |

Decision table:

| Work | Context |
| --- | --- |
| Entity/player | entity scheduler |
| Block/location | region scheduler for the owning location |
| Server-wide | global scheduler |
| File/DB/HTTP | async, then return to entity/region before world access |
| Spigot fallback | Bukkit scheduler |

### Entity scheduler rules

PaperMC `paper/dev/api/scheduler`:

- "A task scheduled on it only runs while the entity is in a world, and it is dropped once the entity is removed."
- "the entity scheduler requires the delay and period to be at least 1 tick. Passing 0 to `runDelayed` or `runAtFixedRate` throws an `IllegalArgumentException`."
- "The retired callback is run instead of the task if the entity is removed before the task could be run. It may be `null` if you do not need it. If the entity has already been removed when you schedule the task, nothing is scheduled and `null` is returned."

Use a retired callback or `isValid()` check for every entity task. The analyzer requires at least one `isValid()` guard in the plugin when an entity scheduler is present (`FOLIA010`).

### Minimum delay

- Every delayed or repeating task uses delay >= 1 and period >= 1.
- `runTask(...)` on the legacy scheduler is immediate; if you write a shared facade, keep the legacy immediate path only for non-Folia fallback and map zero-delay Folia requests to `execute(...)` or `run(...)`, never to a zero-delay `runDelayed`/`runAtFixedRate`.
- `FOLIA004` catches literal `0` delays and periods passed to scheduling calls.

## Teleports

PaperMC `paper/dev/entity-teleport`:

- "If you expect to teleport into unloaded chunks, it is recommended to use the `teleportAsync` API, as it avoids doing synchronous chunk loads".
- "You should **NEVER** call `.get()`/`.join()` on the `teleportAsync` `Future` on the main thread, as it **WILL** deadlock your server, if the chunk you're teleporting into is not loaded."

Convert `entity.teleport(location)` to `entity.teleportAsync(location)` and continue inside `thenAccept`/`whenComplete`. Keep permission checks and argument validation before starting the teleport. If the destination is on another region, Folia schedules the move itself; do not wrap `teleportAsync` in a synchronous region task that blocks.

## Concurrent state

Folia regions tick in parallel. Any field reachable from more than one region must be safe under concurrent access or confined to one schedule boundary.

- Replace unsynchronized static `HashMap`, `ArrayList`, `HashSet`, and ad-hoc `synchronized` blocks with `ConcurrentHashMap`, `CopyOnWriteArrayList`, `ConcurrentLinkedQueue`, or atomics.
- Prefer per-player maps keyed by `UUID` over static fields on a listener or command.
- Do not hold a Bukkit/Paper world, block, or entity reference across async boundaries. Re-resolve by `UUID`/`Location` on the owning thread.
- World edits must run on the region owning the block; entity edits must run on the entity's scheduler.

## NMS, packets, and reflection

Folia builds remap internal classes and split world state. Code that touches `net.minecraft.server`, `org.bukkit.craftbukkit`, `PacketPlayOut*`, or `ServerPlayer` needs manual review even when it compiles against a Paper jar.

- Replace with a Paper API where one exists.
- If no API exists, determine which region owns the mutated state and run the call on that region thread.
- Keep all NMS calls behind one adapter class so a version bump touches one file.
- The analyzer reports `FOLIA008` on NMS imports and packet types; it is a flag for manual work, not proof of breakage.

## Single SchedulerFacade rule

Every scheduler lookup and call lives in one class named `SchedulerFacade`. Commands and listeners call plain methods such as `runGlobal`, `runRegion`, `runForPlayerLater`, and never touch `Bukkit.getScheduler()` or `getRegionScheduler()` directly.

`FOLIA007` reports scheduler access outside `SchedulerFacade`. `FOLIA002` exempts legacy scheduler calls inside `SchedulerFacade` only when the class also contains the RegionizedServer probe, so the fallback branch is provably guarded. A converted plugin has one facade; splitting scheduler logic across classes fails the rule.

## Hot events

PaperMC Folia FAQ says Folia is built for servers with spread-out players. `PlayerMoveEvent` and `BlockPhysicsEvent` fire constantly and dominate profiles when handled badly.

- Do not add or change logic in those handlers without a Spark profile.
- Record evidence in a source comment: `// spark-measured: <profile date and finding>`.
- Prefer cancelling early, avoiding allocation, and limiting checks to changed blocks (`event.getFrom().getBlock().equals(event.getTo().getBlock())` for move events).
- The analyzer reports `FOLIA009` on a hot-event handler in a class that lacks a `spark-measured:` marker.

## Compile target

The converted fixture was compiled with JDK 21+ and Paper API:

```
io.papermc.paper:paper-api:26.3.build.277-stable
```

Paper API includes the Folia scheduler classes, so a plugin compiled against it can safely reference them inside `if (isFolia())` branches. A Spigot-only build needs to avoid referencing Folia classes at all, or place them behind reflection. The analyzer does not compile; run the project's real build after conversion.

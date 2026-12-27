# Migration patterns

Concrete before/after patterns used by `skillcraft` conversion. Each pattern maps to an analyzer rule so a conversion can be checked mechanically.

## 1. Add the Folia descriptor flag (`FOLIA001`)

Before:

```yaml
name: ExamplePlugin
version: 1.0.0
main: dev.example.ExamplePlugin
api-version: '1.21'
```

After:

```yaml
name: ExamplePlugin
version: 1.0.0
main: dev.example.ExamplePlugin
api-version: '1.21'
folia-supported: true
commands:
  heal:
    description: Heals a player
    usage: /heal
    permission: example.heal
permissions:
  example.heal:
    default: op
```

Add the flag only when the remaining findings are fixed. Keep the existing indentation and quoting style.

## 2. Introduce the single SchedulerFacade (`FOLIA002`, `FOLIA004`, `FOLIA006`, `FOLIA007`, `FOLIA010`)

Before:

```java
package dev.example;

import org.bukkit.Bukkit;
import org.bukkit.Location;
import org.bukkit.entity.Player;
import org.bukkit.plugin.java.JavaPlugin;

public final class AnnounceTask {
    private final JavaPlugin plugin;

    public AnnounceTask(JavaPlugin plugin) {
        this.plugin = plugin;
    }

    public void start(Player player) {
        Bukkit.getScheduler().runTaskTimer(plugin, () -> {
            player.sendMessage("Still online");
        }, 0L, 20L);
    }

    public void touch(Location location) {
        Bukkit.getScheduler().runTask(plugin, () -> location.getBlock().setType(org.bukkit.Material.BEEHIVE));
    }
}
```

After (`SchedulerFacade.java` plus caller). The facade uses reflection so it compiles against Bukkit only and links on Spigot, Paper, and Folia from one JAR:

```java
package dev.example;

import java.lang.reflect.Method;
import java.util.function.Consumer;
import org.bukkit.Bukkit;
import org.bukkit.Location;
import org.bukkit.entity.Player;
import org.bukkit.plugin.Plugin;
import org.bukkit.plugin.java.JavaPlugin;

final class SchedulerFacade {
    private static final boolean FOLIA = detectFolia();
    private final JavaPlugin plugin;

    SchedulerFacade(JavaPlugin plugin) {
        this.plugin = plugin;
    }

    private static boolean detectFolia() {
        try {
            Class.forName("io.papermc.paper.threadedregions.RegionizedServer");
            return true;
        } catch (ClassNotFoundException | LinkageError ignored) {
            return false;
        }
    }

    void runRegion(Location location, Runnable job) {
        if (FOLIA) {
            try {
                Class<?> regionType = Class.forName(
                        "io.papermc.paper.threadedregions.scheduler.RegionScheduler");
                Object server = plugin.getServer();
                Object scheduler = server.getClass().getMethod("getRegionScheduler").invoke(server);
                Method execute = regionType.getMethod(
                        "execute", Plugin.class, Location.class, Runnable.class);
                execute.invoke(scheduler, plugin, location, job);
                return;
            } catch (ReflectiveOperationException | LinkageError ignored) {
                plugin.getLogger().warning("Region scheduler lookup failed; using the Bukkit scheduler");
            }
        }
        Bukkit.getScheduler().runTask(plugin, job);
    }

    void repeatForPlayer(Player player, long delayTicks, long periodTicks, Runnable job) {
        if (delayTicks < 1L || periodTicks < 1L) {
            throw new IllegalArgumentException("delay and period must be at least 1 tick");
        }
        if (!player.isValid()) {
            return;
        }
        if (FOLIA) {
            try {
                Class<?> entityType = Class.forName(
                        "io.papermc.paper.threadedregions.scheduler.EntityScheduler");
                Object scheduler = player.getClass().getMethod("getScheduler").invoke(player);
                Method runAtFixedRate = entityType.getMethod(
                        "runAtFixedRate", Plugin.class, Consumer.class, Runnable.class, long.class, long.class);
                Consumer<Object> task = scheduled -> {
                    if (player.isValid()) {
                        job.run();
                    }
                };
                Runnable retired = () -> plugin.getLogger().fine("Player retired before task ran");
                Object scheduled = runAtFixedRate.invoke(
                        scheduler, plugin, task, retired, delayTicks, periodTicks);
                if (scheduled == null) {
                    plugin.getLogger().fine("Player scheduler rejected task");
                }
                return;
            } catch (ReflectiveOperationException | LinkageError ignored) {
                plugin.getLogger().warning("Entity scheduler lookup failed; using the Bukkit scheduler");
            }
        }
        Bukkit.getScheduler().runTaskTimer(plugin, () -> {
            if (player.isValid()) {
                job.run();
            }
        }, delayTicks, periodTicks);
    }
}
```

The reflection strings are only resolved inside the `FOLIA` branch. No `io.papermc.paper.threadedregions.*` import appears in the shared class, so a Spigot server never links a Folia-only type.

Caller:

```java
package dev.example;

import org.bukkit.Location;
import org.bukkit.entity.Player;

final class AnnounceTask {
    private final SchedulerFacade scheduler;

    AnnounceTask(SchedulerFacade scheduler) {
        this.scheduler = scheduler;
    }

    void start(Player player) {
        scheduler.repeatForPlayer(player, 1L, 20L, () -> player.sendMessage("Still online"));
    }

    void touch(Location location) {
        scheduler.runRegion(location, () -> location.getBlock().setType(org.bukkit.Material.BEEHIVE));
    }
}
```

Rules that must hold in the result:

- Exactly one class owns scheduler lookups (`FOLIA007`).
- Legacy `Bukkit.getScheduler()` appears only in the non-Folia branch of the facade, and the facade contains the `Class.forName("io.papermc.paper.threadedregions.RegionizedServer")` probe (`FOLIA002`, `FOLIA006`).
- The shared facade has no Folia-only imports; the Folia scheduler types are loaded reflectively only after detection succeeds, so the same JAR links and runs on Spigot.
- Every delay and period is >= 1 (`FOLIA004`).
- Entity work uses the retired callback or `isValid()` (`FOLIA010`).

## 3. Replace synchronous teleports (`FOLIA003`)

Before:

```java
player.teleport(target);
```

After:

```java
player.teleportAsync(target).whenComplete((moved, error) -> {
    if (error != null || !Boolean.TRUE.equals(moved)) {
        plugin.getLogger().warning("Teleport failed for " + player.getUniqueId());
    }
});
```

Spigot fallback (only when the plugin must also link and run on Spigot, behind platform detection or a Paper-only adapter class):

```java
if (!player.teleport(target)) {
    plugin.getLogger().warning("Teleport failed for " + player.getUniqueId());
}
```

Call `teleportAsync` on the entity's owning thread, then let the future complete. Never call `.get()` or `.join()`. If the plugin needs to act after arrival, put that action inside the completion callback; do not assume the destination chunk is loaded on the calling thread.

For non-player entities use the same API. For players, the destination `Location` should be cloned before the async hop. On Spigot the fallback is the synchronous `player.teleport(target)`; keep the `teleportAsync` call in a Paper/Folia adapter loaded only after detection so Spigot never links the Paper-only method.

## 4. Confine or make static state concurrent (`FOLIA005`)

Before:

```java
private static final Map<UUID, Location> HOMES = new HashMap<>();
```

After:

```java
private final Map<UUID, Location> homes = new ConcurrentHashMap<>();
```

- Strongest fix: remove `static` and put the map on the `JavaPlugin` instance. Each plugin owns one map; the instance is reachable from commands and listeners.
- If the state truly must be static (for example a shared service registry), use `ConcurrentHashMap`, `CopyOnWriteArrayList`, or `AtomicReference`.
- Do not iterate a concurrent collection and mutate it in the same loop without copying keys first.
- Store immutable values. Call `location.clone()` on the way in and out if the location can be mutated later.

## 5. Guard entity work and retire callbacks (`FOLIA010`)

- Check `player.isValid()` before scheduling and inside every scheduled task.
- Pass a retired callback so a task cancelled by entity removal is observable.
- Treat a `null` return from `run`, `runDelayed`, or `runAtFixedRate` as "not scheduled".
- Do not keep a player reference alive in a global task longer than necessary; remove the task when the player quits if a plugin-owned timer is used instead.

## 6. Split NMS and packet access (`FOLIA008`)

Before:

```java
net.minecraft.server.level.ServerPlayer handle = ((org.bukkit.craftbukkit.CraftPlayer) player).getHandle();
handle.connection.send(new net.minecraft.network.protocol.game.ClientboundSystemChatPacket("hello", false));
```

After: route through a Paper API call when one exists.

```java
player.sendMessage(net.kyori.adventure.text.Component.text("hello"));
```

If no API exists, isolate the NMS call in one adapter and run it on the entity's scheduler or the region owning the target data. The analyzer only flags the access; review the packet direction (outbound packets are usually safe on the entity thread, inbound mutations must be applied on the owning region). Folia's internal class names change between Minecraft versions; never scatter them across listeners.

## 7. Measure hot events before rewriting (`FOLIA009`)

```java
@EventHandler
public void onMove(PlayerMoveEvent event) {
    // spark-measured: 2026-01-15 profile showed 4% tick time in getTo().getBlockY(); guard below replaces two chunk lookups with Y-only check.
    if (event.getTo().getBlockY() < -60) {
        event.setCancelled(true);
    }
}
```

1. Run Spark on the Folia test server with a realistic player count.
2. Capture the profile and name the handler that dominates tick time.
3. Keep the change minimal and record the evidence in a comment.
4. Re-measure after the change; keep the diff only if tick time drops.

## 8. Permission and input hardening (`SEC001`, `SEC002`, `SEC007`)

Give every command a permission node in the descriptor and an early check in the executor.

```java
@Override
public boolean onCommand(CommandSender sender, Command command, String label, String[] args) {
    if (!sender.hasPermission("example.heal")) {
        sender.sendMessage("You do not have permission.");
        return true;
    }
    if (args.length != 0) {
        sender.sendMessage("Usage: /heal");
        return true;
    }
    if (!(sender instanceof Player player) || !player.isValid()) {
        sender.sendMessage("Only a valid player can use this command.");
        return true;
    }
    player.setHealth(player.getAttribute(org.bukkit.attribute.Attribute.MAX_HEALTH).getValue());
    return true;
}
```

Validate before any file, command, network, or numeric sink. Prefer allowlists over denylists. Reject with a clear message and `return true` on bad input.

## 9. SQL, shell, URL, auth (`SEC003`-`SEC006`)

- SQL: `PreparedStatement` with `?` placeholders. Never concatenate a player name into a query.
- Shell/exec: avoid it; if unavoidable, pass arguments as a list and never through a shell string.
- URLs: allowlist schemes (`https`), allowlist hosts, reject loopback and link-local addresses, set connect/read timeouts.
- Op/privilege: never call `setOp(true)` or grant a permission based on command arguments. Gate on a declared permission.
- Secrets: no hardcoded tokens in source or `plugin.yml`; load from environment, a gitignored config, or a secret manager. Rotate any exposed value before rewriting history.

## 10. Verification loop

1. `python scripts/analyze.py <plugin_dir> --format markdown` before editing, save the baseline.
2. Apply patterns above in rule order: descriptor, facade, teleport, state, NMS, hot event, security.
3. Run the analyzer again; aim for zero findings or a written justification per remaining finding.
4. Build the plugin against its real target (`Paper API` or the project's Gradle/Maven setup).
5. Run the live Folia checklist in the root `README.md`. Static analysis and MockBukkit-style tests do not emulate Folia's region scheduler.

## 11. Chunk access without blocking (`FOLIA011`)

Before:

```java
Block block = location.getBlock();
```

After:

```java
location.getWorld().getChunkAtAsync(location).thenAccept(chunk -> {
    Block block = chunk.getBlock(location.getBlockX() & 0xF, location.getBlockY(), location.getBlockZ() & 0xF);
    plugin.getServer().getRegionScheduler().execute(plugin, location, () -> block.setType(Material.STONE));
});
```

Spigot fallback (synchronous, only when the plugin must run on Spigot without the Paper API):

```java
Chunk chunk = location.getWorld().getChunkAt(location);
Block block = chunk.getBlock(location.getBlockX() & 0xF, location.getBlockY(), location.getBlockZ() & 0xF);
block.setType(Material.STONE);
```

`getChunkAtAsync` is the mechanical `--fix` target for `getChunkAt(`. Keep the continuation short and schedule the mutation on the owning region. Keep the Spigot `getChunkAt` path in a platform adapter or behind detection so the shared class does not require the Paper API.

## 12. Keep world mutations on the region thread (`FOLIA012`, `FOLIA013`, `FOLIA014`)

- Async callbacks do computation and I/O only; hand results to `Server.getRegionScheduler().execute(...)` or `entity.getScheduler().run(...)` before touching blocks, entities, or inventories (`FOLIA012`).
- Never call methods on an entity of another region from the current tick thread; hop through that entity's scheduler (`FOLIA013`).
- Never call `Bukkit.getPlayer(...)` inside an async or global task; carry a `UUID` and resolve it inside the region/entity task (`FOLIA014`).

## 13. Architecture rules that stay manual (`ARCH001`, `ARCH007`, `ARCH010`)

These three rules have no mechanical patch; the analyzer reports them and the conversion applies them by hand.

- `ARCH001` — split any class over roughly 800 lines by feature: listener, command, service, repository.
- `ARCH007` — move package-by-layer (`listeners/`, `commands/`, `managers/`) to package-by-feature (`home/`, `kit/`, `gui/`) with internal layering.
- `ARCH010` — move hardcoded user-facing strings into config or a message service.

## 14. Full rule alignment

The canonical rule table is generated from `scripts/analyze.py` `RULES` into both `SKILL.md` files and covers all 131 rules: `FOLIA001`–`FOLIA014`, `ARCH001`–`ARCH016`, `PERF001`–`PERF020`, `GUI001`–`GUI019`, `COLOR001`–`COLOR014`, `SEC001`–`SEC030`, `STAB001`–`STAB018`. Each rule's title, severity, remediation, `automated` flag, and `fix` tag in that table match `analyze.RULES` exactly; §1–§13 above give worked before/after patterns for the highest-frequency conversion rules, and the category references (`architecture-patterns.md`, `performance-playbook.md`, `gui-patterns.md`, `color-and-text.md`, `stability-checklist.md`, `security-checklist.md`) carry the detailed playbooks for the rest.

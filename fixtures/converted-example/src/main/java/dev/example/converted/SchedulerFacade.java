package dev.example.converted;

import io.papermc.paper.threadedregions.scheduler.EntityScheduler;
import io.papermc.paper.threadedregions.scheduler.ScheduledTask;
import org.bukkit.Bukkit;
import org.bukkit.Location;
import org.bukkit.entity.Player;
import org.bukkit.plugin.java.JavaPlugin;

/**
 * Single scheduler boundary for Paper, Folia, and Spigot.
 * Folia API classes are only touched after runtime detection succeeds.
 */
final class SchedulerFacade {
    private static final boolean FOLIA = detectFolia();
    private final JavaPlugin plugin;

    SchedulerFacade(JavaPlugin plugin) {
        this.plugin = plugin;
    }

    static boolean isFolia() {
        return FOLIA;
    }

    private static boolean detectFolia() {
        try {
            Class.forName("io.papermc.paper.threadedregions.RegionizedServer");
            return true;
        } catch (ClassNotFoundException | LinkageError ignored) {
            return false;
        }
    }

    void runGlobal(Runnable job) {
        if (FOLIA) {
            plugin.getServer().getGlobalRegionScheduler().execute(plugin, job);
        } else {
            Bukkit.getScheduler().runTask(plugin, job);
        }
    }

    void runRegion(Location location, Runnable job) {
        if (FOLIA) {
            plugin.getServer().getRegionScheduler().execute(plugin, location, job);
        } else {
            Bukkit.getScheduler().runTask(plugin, job);
        }
    }

    void runForPlayerLater(Player player, long delayTicks, Runnable job) {
        if (delayTicks < 1L) {
            throw new IllegalArgumentException("delayTicks must be at least 1");
        }
        if (!player.isValid()) {
            return;
        }
        if (FOLIA) {
            EntityScheduler scheduler = player.getScheduler();
            ScheduledTask task = scheduler.runDelayed(plugin, scheduled -> {
                if (player.isValid()) {
                    job.run();
                }
            }, () -> plugin.getLogger().fine("Player retired before task ran"), delayTicks);
            if (task == null) {
                plugin.getLogger().fine("Player scheduler rejected task");
            }
        } else {
            Bukkit.getScheduler().runTaskLater(plugin, () -> {
                if (player.isValid()) {
                    job.run();
                }
            }, delayTicks);
        }
    }
}

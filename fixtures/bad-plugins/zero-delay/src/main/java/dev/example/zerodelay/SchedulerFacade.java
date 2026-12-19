package dev.example.zerodelay;

import io.papermc.paper.threadedregions.scheduler.RegionScheduler;
import org.bukkit.Location;
import org.bukkit.plugin.java.JavaPlugin;

final class SchedulerFacade {
    private final JavaPlugin plugin;
    private final RegionScheduler regionScheduler;

    SchedulerFacade(JavaPlugin plugin) {
        this.plugin = plugin;
        this.regionScheduler = plugin.getServer().getRegionScheduler();
    }

    static boolean isFolia() {
        try {
            Class.forName("io.papermc.paper.threadedregions.RegionizedServer");
            return true;
        } catch (ClassNotFoundException ignored) {
            return false;
        }
    }

    void later(Location location, Runnable job) {
        regionScheduler.runDelayed(plugin, location, task -> job.run(), 0L);
    }
}

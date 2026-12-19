package dev.example.nofallback;

import org.bukkit.plugin.java.JavaPlugin;

final class SchedulerFacade {
    private final JavaPlugin plugin;

    SchedulerFacade(JavaPlugin plugin) {
        this.plugin = plugin;
    }

    void runGlobal(Runnable job) {
        plugin.getServer().getGlobalRegionScheduler().execute(plugin, job);
    }
}

package dev.example.legacy;

import org.bukkit.Bukkit;
import org.bukkit.Location;
import org.bukkit.plugin.java.JavaPlugin;

final class SchedulerFacade {
    private final JavaPlugin plugin;

    SchedulerFacade(JavaPlugin plugin) {
        this.plugin = plugin;
    }

    void announce(Location location) {
        Bukkit.getScheduler().runTaskLater(plugin, () -> plugin.getLogger().info("tick"), 20L);
    }
}

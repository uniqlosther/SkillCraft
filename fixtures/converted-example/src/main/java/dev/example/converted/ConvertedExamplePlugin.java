package dev.example.converted;

import java.util.Map;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import org.bukkit.Location;
import org.bukkit.command.PluginCommand;
import org.bukkit.plugin.java.JavaPlugin;

public final class ConvertedExamplePlugin extends JavaPlugin {
    private final Map<UUID, Location> homes = new ConcurrentHashMap<>();
    private SchedulerFacade scheduler;

    @Override
    public void onEnable() {
        scheduler = new SchedulerFacade(this);
        PluginCommand setHome = getCommand("sethome");
        PluginCommand home = getCommand("home");
        if (setHome != null) {
            setHome.setExecutor(new SetHomeCommand(this));
        }
        if (home != null) {
            home.setExecutor(new HomeCommand(this));
        }
    }

    SchedulerFacade scheduler() {
        return scheduler;
    }

    Map<UUID, Location> homes() {
        return homes;
    }
}

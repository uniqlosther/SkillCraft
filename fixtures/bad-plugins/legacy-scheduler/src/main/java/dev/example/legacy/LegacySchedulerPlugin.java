package dev.example.legacy;

import org.bukkit.plugin.java.JavaPlugin;

public final class LegacySchedulerPlugin extends JavaPlugin {
    @Override
    public void onEnable() {
        new SchedulerFacade(this);
    }
}

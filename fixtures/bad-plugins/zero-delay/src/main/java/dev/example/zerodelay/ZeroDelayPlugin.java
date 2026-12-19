package dev.example.zerodelay;

import org.bukkit.plugin.java.JavaPlugin;

public final class ZeroDelayPlugin extends JavaPlugin {
    @Override
    public void onEnable() {
        new SchedulerFacade(this);
    }
}

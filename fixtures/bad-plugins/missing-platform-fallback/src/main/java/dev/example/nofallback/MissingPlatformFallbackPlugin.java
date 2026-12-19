package dev.example.nofallback;

import org.bukkit.plugin.java.JavaPlugin;

public final class MissingPlatformFallbackPlugin extends JavaPlugin {
    @Override
    public void onEnable() {
        new SchedulerFacade(this).runGlobal(() -> getLogger().info("Started"));
    }
}

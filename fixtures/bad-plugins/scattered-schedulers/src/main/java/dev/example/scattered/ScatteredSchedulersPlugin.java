package dev.example.scattered;

import org.bukkit.plugin.java.JavaPlugin;

public final class ScatteredSchedulersPlugin extends JavaPlugin {
    @Override
    public void onEnable() {
        getServer().getPluginManager().registerEvents(new JoinListener(this), this);
    }
}

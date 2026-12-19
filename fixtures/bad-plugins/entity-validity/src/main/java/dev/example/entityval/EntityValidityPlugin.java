package dev.example.entityval;

import org.bukkit.plugin.java.JavaPlugin;

public final class EntityValidityPlugin extends JavaPlugin {
    @Override
    public void onEnable() {
        getServer().getPluginManager().registerEvents(new JoinListener(this), this);
    }
}

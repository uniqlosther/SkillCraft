package dev.example.missingflag;

import org.bukkit.plugin.java.JavaPlugin;

public final class MissingFoliaFlagPlugin extends JavaPlugin {
    @Override
    public void onEnable() {
        getLogger().info("Enabled without folia-supported: true");
    }
}

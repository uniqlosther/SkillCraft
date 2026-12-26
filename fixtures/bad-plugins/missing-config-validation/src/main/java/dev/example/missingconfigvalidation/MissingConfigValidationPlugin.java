package dev.example.missingconfigvalidation;

import org.bukkit.plugin.java.JavaPlugin;

public final class MissingConfigValidationPlugin extends JavaPlugin {
    @Override
    public void onEnable() {
        String host = getConfig().getString("database.host");
        int port = getConfig().getInt("database.port");
        getLogger().info(host + ":" + port);
    }
}

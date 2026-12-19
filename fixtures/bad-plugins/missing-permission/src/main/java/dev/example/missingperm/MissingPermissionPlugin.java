package dev.example.missingperm;

import org.bukkit.command.PluginCommand;
import org.bukkit.plugin.java.JavaPlugin;

public final class MissingPermissionPlugin extends JavaPlugin {
    @Override
    public void onEnable() {
        PluginCommand command = getCommand("heal");
        if (command != null) {
            command.setExecutor(new HealCommand());
        }
    }
}

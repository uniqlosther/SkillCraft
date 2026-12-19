package dev.example.unsafeinput;

import org.bukkit.command.PluginCommand;
import org.bukkit.plugin.java.JavaPlugin;

public final class UnsafeInputPlugin extends JavaPlugin {
    @Override
    public void onEnable() {
        PluginCommand command = getCommand("open");
        if (command != null) {
            command.setExecutor(new OpenCommand());
        }
    }
}

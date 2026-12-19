package dev.example.authbypass;

import org.bukkit.command.PluginCommand;
import org.bukkit.plugin.java.JavaPlugin;

public final class AuthBypassPlugin extends JavaPlugin {
    @Override
    public void onEnable() {
        PluginCommand command = getCommand("promote");
        if (command != null) {
            command.setExecutor(new PromoteCommand());
        }
    }
}

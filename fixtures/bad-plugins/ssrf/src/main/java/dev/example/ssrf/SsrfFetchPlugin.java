package dev.example.ssrf;

import org.bukkit.command.PluginCommand;
import org.bukkit.plugin.java.JavaPlugin;

public final class SsrfFetchPlugin extends JavaPlugin {
    @Override
    public void onEnable() {
        PluginCommand command = getCommand("fetch");
        if (command != null) {
            command.setExecutor(new FetchCommand());
        }
    }
}

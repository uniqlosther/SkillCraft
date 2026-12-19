package dev.example.sqli;

import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.SQLException;
import org.bukkit.command.PluginCommand;
import org.bukkit.plugin.java.JavaPlugin;

public final class SqlInjectionPlugin extends JavaPlugin {
    @Override
    public void onEnable() {
        PluginCommand command = getCommand("lookup");
        if (command == null) {
            return;
        }
        try {
            Connection connection = DriverManager.getConnection("jdbc:sqlite:players.db");
            command.setExecutor(new LookupCommand(connection));
        } catch (SQLException exception) {
            getLogger().warning("Database unavailable: " + exception.getMessage());
        }
    }
}

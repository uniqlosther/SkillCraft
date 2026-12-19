package dev.example.sqli;

import java.sql.Connection;
import java.sql.SQLException;
import java.sql.Statement;
import org.bukkit.command.Command;
import org.bukkit.command.CommandExecutor;
import org.bukkit.command.CommandSender;

public final class LookupCommand implements CommandExecutor {
    private final Connection connection;

    public LookupCommand(Connection connection) {
        this.connection = connection;
    }

    @Override
    public boolean onCommand(CommandSender sender, Command command, String label, String[] args) {
        if (!sender.hasPermission("sqli.lookup")) {
            return true;
        }
        try (Statement statement = connection.createStatement()) {
            statement.executeQuery("SELECT uuid FROM players WHERE name = '" + args[0] + "'");
        } catch (SQLException exception) {
            sender.sendMessage("lookup failed");
        }
        return true;
    }
}

package dev.example.converted;

import org.bukkit.Location;
import org.bukkit.command.Command;
import org.bukkit.command.CommandExecutor;
import org.bukkit.command.CommandSender;
import org.bukkit.entity.Player;

public final class HomeCommand implements CommandExecutor {
    private final ConvertedExamplePlugin plugin;

    public HomeCommand(ConvertedExamplePlugin plugin) {
        this.plugin = plugin;
    }

    @Override
    public boolean onCommand(CommandSender sender, Command command, String label, String[] args) {
        if (!sender.hasPermission("converted.home")) {
            return true;
        }
        if (!(sender instanceof Player player) || !player.isValid()) {
            sender.sendMessage("Only a valid player can teleport home.");
            return true;
        }
        Location target = plugin.homes().get(player.getUniqueId());
        if (target == null) {
            sender.sendMessage("No home saved.");
            return true;
        }
        player.teleportAsync(target).whenComplete((moved, error) -> {
            if (error != null || !Boolean.TRUE.equals(moved)) {
                plugin.getLogger().warning("Home teleport failed for " + player.getUniqueId());
            }
        });
        return true;
    }
}

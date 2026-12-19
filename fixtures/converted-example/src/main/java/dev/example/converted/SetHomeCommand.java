package dev.example.converted;

import org.bukkit.command.Command;
import org.bukkit.command.CommandExecutor;
import org.bukkit.command.CommandSender;
import org.bukkit.entity.Player;

public final class SetHomeCommand implements CommandExecutor {
    private final ConvertedExamplePlugin plugin;

    public SetHomeCommand(ConvertedExamplePlugin plugin) {
        this.plugin = plugin;
    }

    @Override
    public boolean onCommand(CommandSender sender, Command command, String label, String[] args) {
        if (!sender.hasPermission("converted.sethome")) {
            return true;
        }
        if (!(sender instanceof Player player) || !player.isValid()) {
            sender.sendMessage("Only a valid player can set a home.");
            return true;
        }
        plugin.scheduler().runForPlayerLater(player, 1L, () -> {
            plugin.homes().put(player.getUniqueId(), player.getLocation().clone());
            player.sendMessage("Home saved.");
        });
        return true;
    }
}

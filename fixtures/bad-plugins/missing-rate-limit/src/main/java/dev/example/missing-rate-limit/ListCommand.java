package dev.example.missingratelimit;

import org.bukkit.Bukkit;
import org.bukkit.command.Command;
import org.bukkit.command.CommandExecutor;
import org.bukkit.command.CommandSender;
import org.bukkit.entity.Player;

public final class ListCommand implements CommandExecutor {
    @Override
    public boolean onCommand(CommandSender sender, Command command, String label, String[] args) {
        if (!sender.hasPermission("fixture.list")) {
            return true;
        }
        for (Player online : Bukkit.getOnlinePlayers()) {
            sender.sendMessage(online.getName());
        }
        return true;
    }
}

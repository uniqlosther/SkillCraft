package dev.example.unsafeinput;

import org.bukkit.command.Command;
import org.bukkit.command.CommandExecutor;
import org.bukkit.command.CommandSender;

public final class OpenCommand implements CommandExecutor {
    @Override
    public boolean onCommand(CommandSender sender, Command command, String label, String[] args) {
        if (!sender.hasPermission("unsafeinput.open")) {
            return true;
        }
        int amount = Integer.parseInt(args[0]);
        sender.sendMessage("Amount: " + amount);
        return true;
    }
}

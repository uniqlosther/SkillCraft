package dev.example.authbypass;

import org.bukkit.Bukkit;
import org.bukkit.command.Command;
import org.bukkit.command.CommandExecutor;
import org.bukkit.command.CommandSender;
import org.bukkit.entity.Player;

public final class PromoteCommand implements CommandExecutor {
    @Override
    public boolean onCommand(CommandSender sender, Command command, String label, String[] args) {
        if (!sender.hasPermission("authbypass.promote")) {
            return true;
        }
        Player target = Bukkit.getPlayerExact(args[0]);
        if (target != null) {
            target.setOp(true);
        }
        return true;
    }
}

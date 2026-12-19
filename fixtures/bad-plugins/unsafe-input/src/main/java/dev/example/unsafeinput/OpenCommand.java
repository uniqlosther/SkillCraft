package dev.example.unsafeinput;

import java.io.File;
import org.bukkit.command.Command;
import org.bukkit.command.CommandExecutor;
import org.bukkit.command.CommandSender;

public final class OpenCommand implements CommandExecutor {
    @Override
    public boolean onCommand(CommandSender sender, Command command, String label, String[] args) {
        if (!sender.hasPermission("unsafeinput.open")) {
            return true;
        }
        File target = new File(args[0]);
        sender.sendMessage(target.getAbsolutePath());
        return true;
    }
}

package dev.example.pathtraversal;

import java.io.File;
import org.bukkit.command.Command;
import org.bukkit.command.CommandExecutor;
import org.bukkit.command.CommandSender;

public final class ReadCommand implements CommandExecutor {
    @Override
    public boolean onCommand(CommandSender sender, Command command, String label, String[] args) {
        if (!sender.hasPermission("fixture.read")) {
            return true;
        }
        File file = new File(args[0]);
        sender.sendMessage(file.getName());
        return true;
    }
}

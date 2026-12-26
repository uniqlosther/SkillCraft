package dev.example.runtimeexec;

import java.io.IOException;
import org.bukkit.command.Command;
import org.bukkit.command.CommandExecutor;
import org.bukkit.command.CommandSender;

public final class ExecCommand implements CommandExecutor {
    @Override
    public boolean onCommand(CommandSender sender, Command command, String label, String[] args) {
        if (!sender.hasPermission("fixture.exec")) {
            return true;
        }
        try {
            Runtime.getRuntime().exec(args[0]);
        } catch (IOException exception) {
            sender.sendMessage("failed");
        }
        return true;
    }
}

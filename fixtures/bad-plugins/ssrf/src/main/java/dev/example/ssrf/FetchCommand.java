package dev.example.ssrf;

import java.io.IOException;
import java.net.URL;
import org.bukkit.command.Command;
import org.bukkit.command.CommandExecutor;
import org.bukkit.command.CommandSender;

public final class FetchCommand implements CommandExecutor {
    @Override
    public boolean onCommand(CommandSender sender, Command command, String label, String[] args) {
        if (!sender.hasPermission("ssrf.fetch")) {
            return true;
        }
        try {
            URL url = new URL(args[0]);
            sender.sendMessage("Fetching " + url.getHost());
        } catch (IOException exception) {
            sender.sendMessage("bad url");
        }
        return true;
    }
}

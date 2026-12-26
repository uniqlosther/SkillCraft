package dev.example.colorminimessageinjection;

import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.minimessage.MiniMessage;
import org.bukkit.command.Command;
import org.bukkit.command.CommandExecutor;
import org.bukkit.command.CommandSender;
import org.bukkit.entity.Player;

public final class MessageCommand implements CommandExecutor {
    @Override
    public boolean onCommand(CommandSender sender, Command command, String label, String[] args) {
        if (!sender.hasPermission("fixture.msg")) {
            return true;
        }
        if (!(sender instanceof Player player)) {
            return true;
        }
        Component message = MiniMessage.miniMessage().deserialize("<yellow>" + args[0] + "</yellow>");
        player.sendMessage(message);
        return true;
    }
}

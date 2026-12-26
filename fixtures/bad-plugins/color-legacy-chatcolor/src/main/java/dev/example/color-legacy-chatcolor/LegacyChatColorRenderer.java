package dev.example.colorlegacychatcolor;

import org.bukkit.ChatColor;
import org.bukkit.entity.Player;

public final class LegacyChatColorRenderer {
    public String render(Player player) {
        return ChatColor.RED + "Hello " + player.getName();
    }
}

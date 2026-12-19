package dev.example.syncteleport;

import org.bukkit.Location;
import org.bukkit.entity.Player;
import org.bukkit.plugin.java.JavaPlugin;

public final class SyncTeleportPlugin extends JavaPlugin {
    public void sendHome(Player player, Location home) {
        player.teleport(home);
    }
}

package dev.example.converted;

import org.bukkit.event.EventHandler;
import org.bukkit.event.Listener;
import org.bukkit.event.player.PlayerMoveEvent;

public final class MoveGuardListener implements Listener {
    // spark-measured: profile recorded before adding the void guard, see README manual checklist.
    @EventHandler
    public void onMove(PlayerMoveEvent event) {
        if (event.getTo().getBlockY() < -60) {
            event.setCancelled(true);
        }
    }
}

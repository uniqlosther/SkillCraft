package dev.example.staticplayerreference;

import org.bukkit.entity.Player;

public final class PlayerTracker {
    private static Player lastPlayer;

    public static void remember(Player player) {
        lastPlayer = player;
    }

    public static Player get() {
        return lastPlayer;
    }
}

package dev.example.sharedstate;

import java.util.HashMap;
import java.util.Map;
import java.util.UUID;
import org.bukkit.Location;

final class SharedStateStore {
    private static final Map<UUID, Location> HOMES = new HashMap<>();

    static void put(UUID id, Location location) {
        HOMES.put(id, location);
    }

    static Location get(UUID id) {
        return HOMES.get(id);
    }
}

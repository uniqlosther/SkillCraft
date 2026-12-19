package dev.example.sharedstate;

import org.bukkit.plugin.java.JavaPlugin;

public final class SharedStatePlugin extends JavaPlugin {
    @Override
    public void onEnable() {
        SharedStateStore.put(null, null);
    }
}

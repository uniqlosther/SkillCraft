package dev.example.hotevent;

import org.bukkit.plugin.java.JavaPlugin;

public final class HotEventPlugin extends JavaPlugin {
    @Override
    public void onEnable() {
        getServer().getPluginManager().registerEvents(new MoveListener(), this);
    }
}

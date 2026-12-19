package dev.example.nmsaccess;

import org.bukkit.plugin.java.JavaPlugin;

public final class NmsAccessPlugin extends JavaPlugin {
    public String craftPlayerClassName() {
        return "org.bukkit.craftbukkit.entity.CraftPlayer";
    }
}

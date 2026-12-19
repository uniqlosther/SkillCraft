package dev.example.secret;

import org.bukkit.plugin.java.JavaPlugin;

public final class HardcodedSecretPlugin extends JavaPlugin {
    private static final String API_KEY = "sk_live_example_value_123456";

    @Override
    public void onEnable() {
        getLogger().info("Key configured: " + !API_KEY.isEmpty());
    }
}

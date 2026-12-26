package dev.example.missingondisablecleanup;

import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import org.bukkit.plugin.java.JavaPlugin;

public final class MissingOndisableCleanupPlugin extends JavaPlugin {
    private ScheduledExecutorService executor;

    @Override
    public void onEnable() {
        executor = Executors.newSingleThreadScheduledExecutor();
    }
}

package dev.example.blockingchunkload;

import org.bukkit.World;

public final class ChunkLoader {
    public void load(World world, int x, int z) {
        world.getChunkAt(x, z);
    }
}

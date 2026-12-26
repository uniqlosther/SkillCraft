package dev.example.guinocancel;

import java.util.Map;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import org.bukkit.event.EventHandler;
import org.bukkit.event.Listener;
import org.bukkit.event.inventory.InventoryClickEvent;
import org.bukkit.event.inventory.InventoryDragEvent;
import org.bukkit.inventory.InventoryHolder;

public final class GuiNoCancelListener implements Listener {
    private final Map<UUID, Long> lastClick = new ConcurrentHashMap<>();

    @EventHandler(ignoreCancelled = true)
    public void onClick(InventoryClickEvent event) {
        if (!(event.getInventory().getHolder() instanceof InventoryHolder)) return;
        if (event.getClickedInventory() != event.getInventory()) return;
        long now = System.currentTimeMillis();
        Long last = lastClick.get(event.getWhoClicked().getUniqueId());
        if (last != null && now - last < 200L) return;
        lastClick.put(event.getWhoClicked().getUniqueId(), now);
        event.getWhoClicked().sendMessage("clicked");
    }

    @EventHandler(ignoreCancelled = true)
    public void onDrag(InventoryDragEvent event) {
        if (!(event.getInventory().getHolder() instanceof InventoryHolder)) return;
        event.getWhoClicked().sendMessage("dragged");
    }
}

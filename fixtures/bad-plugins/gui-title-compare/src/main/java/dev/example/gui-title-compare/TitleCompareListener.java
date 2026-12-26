package dev.example.guititlecompare;

import org.bukkit.event.EventHandler;
import org.bukkit.event.Listener;
import org.bukkit.event.inventory.InventoryClickEvent;
import org.bukkit.event.inventory.InventoryDragEvent;
import org.bukkit.inventory.InventoryHolder;

public final class TitleCompareListener implements Listener {
    @EventHandler(ignoreCancelled = true)
    public void onClick(InventoryClickEvent event) {
        if (!(event.getInventory().getHolder() instanceof InventoryHolder)) return;
        if (!event.getView().getTitle().equals("Shop")) return;
        if (event.getClickedInventory() != event.getInventory()) return;
        event.setCancelled(true);
    }

    @EventHandler(ignoreCancelled = true)
    public void onDrag(InventoryDragEvent event) {
        if (!(event.getInventory().getHolder() instanceof InventoryHolder)) return;
        if (event.getView().getTitle().equals("Shop")) event.setCancelled(true);
    }
}

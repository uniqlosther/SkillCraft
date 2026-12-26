package dev.example.guiduperace;

import java.util.Map;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import org.bukkit.Material;
import org.bukkit.NamespacedKey;
import org.bukkit.event.EventHandler;
import org.bukkit.event.Listener;
import org.bukkit.event.inventory.InventoryClickEvent;
import org.bukkit.inventory.InventoryHolder;
import org.bukkit.inventory.ItemStack;
import org.bukkit.persistence.PersistentDataType;

public final class DupeListener implements Listener {
    private static final NamespacedKey ACTION_KEY = new NamespacedKey("fixture", "action");
    private final Map<UUID, Long> lastClick = new ConcurrentHashMap<>();

    @EventHandler(ignoreCancelled = true)
    public void onClick(InventoryClickEvent event) {
        if (!(event.getInventory().getHolder() instanceof InventoryHolder)) return;
        if (event.getClickedInventory() != event.getInventory()) return;
        long now = System.currentTimeMillis();
        Long last = lastClick.get(event.getWhoClicked().getUniqueId());
        if (last != null && now - last < 200L) return;
        lastClick.put(event.getWhoClicked().getUniqueId(), now);
        event.setCancelled(true);
        ItemStack clicked = event.getCurrentItem();
        if (clicked == null || clicked.getItemMeta() == null) return;
        String action = clicked.getItemMeta().getPersistentDataContainer().get(ACTION_KEY, PersistentDataType.STRING);
        if ("claim".equals(action)) {
            event.getWhoClicked().getInventory().addItem(new ItemStack(Material.DIAMOND));
        }
    }
}

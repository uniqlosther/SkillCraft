# GUI patterns

Reference for `GUI001`-`GUI019`. Scan with `python scripts/analyze.py <dir> --category GUI`. All GUI rules are `[A]` detectors except where noted in the table; review hits in context.

## Rule index

<!-- RULEBOOK:GUI:START -->
| ID | Sev | Title | Fix | Flag |
|---|---|---|---|---|
| GUI001 | high | Use a custom InventoryHolder; never compare title strings | Give every menu a dedicated InventoryHolder and compare the holder, not the title. | [A] |
| GUI002 | high | Always cancel InventoryClickEvent in custom menus | Call event.setCancelled(true) before acting on a click in your menu. | [A] |
| GUI003 | high | Always cancel InventoryDragEvent in custom menus | Call event.setCancelled(true) in every InventoryDragEvent handler for your menu. | [A] |
| GUI004 | high | Process only clicks in the top inventory | Return unless event.getClickedInventory() == event.getInventory(). | [A] |
| GUI005 | high | Tag buttons with PDC action keys; no hardcoded slot actions | Store a PDC action key on every button and dispatch on that key, not on a slot number. | [A] |
| GUI006 | low | Cache NamespacedKey as static final | Extract every NamespacedKey into a private static final field. | [A] |
| GUI007 | medium | Debounce fast clicks (150-200 ms) | Track the last click per player and ignore clicks within 150-200 ms. | [A] |
| GUI008 | medium | Handle shift-click, number keys, double-click, drop and cursor | Cancel or route shift-clicks, number keys, double-clicks, drops, and cursor actions explicitly. | [A] |
| GUI009 | low | Clean up on InventoryCloseEvent and PlayerQuitEvent | Remove per-viewer menu state on close and on quit. | [M] |
| GUI010 | low | Pagination for large menus | Render only the visible page and serialize the page index in the holder. | [M] |
| GUI011 | medium | Async data loads show a placeholder then update on the region thread | Render a placeholder, load asynchronously, then update the inventory on the player's region thread. | [M] |
| GUI012 | high | No item duplication: atomic transaction, re-check inventory | Re-check the item and inventory atomically before removing or adding items; debounce the click. | [A] |
| GUI013 | medium | PDC tamper check for custom items | Store an identifier plus a signature or hash in the PDC and verify both before trusting an item. | [M] |
| GUI014 | high | Open inventory only on the entity or region thread | Never call openInventory from an async continuation; schedule it on the player's entity or region scheduler. | [A] |
| GUI015 | medium | Use Adventure Component titles | Call Bukkit.createInventory(holder, size, Component.text(...)) with an Adventure Component title. | [A] |
| GUI016 | low | InvUI or Menu Type API is an optional documented choice | Document whether you use InvUI, the Menu Type API, or the Paper inventory API. | [M] |
| GUI017 | medium | No reliance on item display name or lore for identity | Identify items through PDC keys, never by comparing display name or lore. | [A] |
| GUI018 | low | Cursor safety: return or clear the cursor on close | Return or clear the cursor item when the menu closes so it cannot be lost. | [M] |
| GUI019 | high | Pagination without bounds check | Clamp page index between 0 and pageCount - 1 before indexing. | [A] |
<!-- RULEBOOK:GUI:END -->

## Menu holder pattern

One holder per open inventory. It carries page state and viewer identity so no static map is needed (`GUI002`, `GUI005`, `GUI014`, `GUI016`).

```java
public final class MenuHolder implements InventoryHolder {
    private final Map<UUID, Integer> pages = new ConcurrentHashMap<>();
    private Inventory inventory;

    @Override public Inventory getInventory() { return inventory; }
    int page(UUID playerId) { return pages.getOrDefault(playerId, 0); }
    void setPage(UUID playerId, int page, int last) {
        pages.put(playerId, Math.max(0, Math.min(page, last)));
    }
    void attach(Inventory inventory) { this.inventory = inventory; }
}
```

## Click guard

Every owned click is cancelled after the inventory is verified as ours (`GUI003`, `GUI004`, `GUI008`).

```java
@EventHandler(ignoreCancelled = true)
public void onClick(InventoryClickEvent event) {
    InventoryHolder holder = event.getInventory().getHolder();
    if (!(holder instanceof MenuHolder menu)) return;
    event.setCancelled(true);
    Inventory clicked = event.getClickedInventory();
    if (clicked == null || !(clicked.getHolder() instanceof MenuHolder)) return;
    if (event.isShiftClick()) return;
    int slot = event.getRawSlot();
    ItemStack item = event.getCurrentItem();
    if (item == null || item.getType().isAir()) return;
    int page = menu.page(event.getWhoClicked().getUniqueId());
    menu.setPage(event.getWhoClicked().getUniqueId(), page + 1, PAGE_COUNT - 1);
}
```

## Drag guard

Cancel drags over the menu inventory and avoid showing one-item drags as updates unless intended (`GUI009`).

```java
@EventHandler(ignoreCancelled = true)
public void onDrag(InventoryDragEvent event) {
    if (event.getInventory().getHolder() instanceof MenuHolder) {
        event.setCancelled(true);
    }
}
```

## Titles, items, lore

- Build titles and item names as Components; set italic false on display names unless the italic look is intended (`GUI011`).
- Lore is `Component.text(...)` or MiniMessage, never `§`/`ChatColor` (`GUI012`).
- Set size 9-54 in steps of 9 and derive slot indexes from it (`GUI006`, `GUI007`).
- Prefer updating existing slots over closing and reopening the menu (`GUI010`); if a reopen is required, guard with a per-player cooldown (`GUI015`).
- Paginate with clamping and a visible page counter (`GUI019`).

## Threads and lifecycle

- On Folia, open the menu inside the player's scheduler context: `player.getScheduler().run(plugin, task -> player.openInventory(inv), null)`.
- On Paper/Spigot, ensure `openInventory` is called from the main thread.
- Check `player.isOnline()` before opening or closing, and listen for `InventoryCloseEvent` to release holder state (`GUI013`).
- Snapshot `inventory.getViewers()` before modifying viewer state (`GUI017`).

## See also

- `references/color-and-text.md` — MiniMessage syntax and safe deserialization
- `references/migration-patterns.md` — entity/player scheduler usage
- `references/stability-checklist.md` — closing and null checks

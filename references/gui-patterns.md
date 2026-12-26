# GUI patterns

Reference for `GUI001`-`GUI019`. Scan with `python scripts/analyze.py <dir> --category GUI`. All GUI rules are `[A]` detectors except where noted in the table; review hits in context.

## Rule index

| Rule | Sev | Detects | Fix | Flag |
|---|---|---|---|---|
| GUI001 | low | Inventory created without an explicit title | Pass the title `Component` or use `MenuHolder`. | [A] |
| GUI002 | high | `createInventory` called with a null holder | Always pass a holder instance that owns the inventory. | [A] |
| GUI003 | high | Click handler does not cancel the event | Cancel every click on an owned inventory. | [A] |
| GUI004 | high | Click handler does not check which inventory was clicked | Verify `event.getClickedInventory()` or the holder type before acting. | [A] |
| GUI005 | high | GUI state kept in a static map | Keep state per-holder or attached to the player's session. | [A] |
| GUI006 | high | Inventory size is not a multiple of 9 or outside bounds | Use sizes 9, 18, 27, 36, 45, or 54. | [A] |
| GUI007 | high | Slot index outside inventory bounds | Derive slots from the inventory size; bounds-check every index. | [A] |
| GUI008 | medium | Shift-click path unguarded | Cancel or handle shift-clicks explicitly before reading the slot. | [A] |
| GUI009 | medium | Drag event not cancelled | Cancel `InventoryDragEvent` when the cursor is over an owned inventory. | [A] |
| GUI010 | low | Menu reopened to refresh instead of updating in place | Update slots in the existing inventory, or track state and redraw intentionally. | [A] |
| GUI011 | low | Display name without an italic reset | Use `Component.text(...).decoration(TextDecoration.ITALIC, false)`. | [A] |
| GUI012 | medium | Lore built with legacy color codes | Build lore as `Component`s or MiniMessage. | [A] |
| GUI013 | low | `closeInventory` called on an already closed view | Check `player.isOnline()` and holder/view validity before closing. | [A] |
| GUI014 | medium | Menu identity inferred from title text | Identify menus by `InventoryHolder` instance, never `getTitle()`. | [A] |
| GUI015 | low | Missing click cooldown where navigation fires | Add a short per-player cooldown for page flips that reopen menus. | [A] |
| GUI016 | medium | InventoryHolder not used for identity | Create a `MenuHolder implements InventoryHolder`. | [A] |
| GUI017 | medium | Viewer collection mutated while iterating | Snapshot viewer ids before iterating and mutating. | [A] |
| GUI018 | high | GUI opened from an async thread | Open inventories only on the player's owning thread. | [A] |
| GUI019 | high | Pagination without bounds check | Clamp page index between 0 and `pageCount - 1`. | [A] |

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

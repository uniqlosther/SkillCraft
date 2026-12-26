package dev.example.dosbooksignpacket;

import org.bukkit.inventory.ItemStack;
import org.bukkit.inventory.meta.BookMeta;

public final class BookWriter {
    public void writePage(ItemStack book, String page) {
        if (!(book.getItemMeta() instanceof BookMeta meta)) {
            return;
        }
        meta.addPage(page);
        book.setItemMeta(meta);
    }
}

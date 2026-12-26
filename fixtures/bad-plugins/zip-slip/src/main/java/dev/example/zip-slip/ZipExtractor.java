package dev.example.zipslip;

import java.io.File;
import java.io.IOException;
import java.util.zip.ZipEntry;
import java.util.zip.ZipInputStream;

public final class ZipExtractor {
    public void extract(ZipInputStream zip, File destination) throws IOException {
        ZipEntry entry;
        while ((entry = zip.getNextEntry()) != null) {
            File target = new File(destination, entry.getName());
            if (target.getParentFile() != null) {
                target.getParentFile().mkdirs();
            }
        }
    }
}

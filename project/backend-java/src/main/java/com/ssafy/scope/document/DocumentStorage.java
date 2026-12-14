package com.ssafy.scope.document;

import com.ssafy.scope.common.ApiException;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.nio.file.attribute.PosixFilePermissions;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;
import java.util.UUID;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Component;
import org.springframework.transaction.support.TransactionSynchronization;
import org.springframework.transaction.support.TransactionSynchronizationManager;

@Component
@Profile("db")
public class DocumentStorage {
    static final int LIMIT = 10 * 1024 * 1024;
    private final Path root;

    public DocumentStorage(@Value("${app.documents.storage-directory:../storage/private-documents}") String directory) {
        this.root = Path.of(directory).toAbsolutePath().normalize();
    }

    String save(byte[] bytes) {
        String key = UUID.randomUUID().toString();
        Path file = path(key);
        boolean created = false;
        try {
            var store = root.getFileSystem();
            boolean posix = store.supportedFileAttributeViews().contains("posix");
            if (posix) {
                Files.createDirectories(root, PosixFilePermissions.asFileAttribute(PosixFilePermissions.fromString("rwx------")));
            } else {
                Files.createDirectories(root);
            }
            if (!Files.isDirectory(root, LinkOption.NOFOLLOW_LINKS)) throw unavailable();
            if (posix) {
                Files.createFile(file, PosixFilePermissions.asFileAttribute(PosixFilePermissions.fromString("rw-------")));
            } else {
                Files.createFile(file);
            }
            created = true;
            try (var output = Files.newOutputStream(file, StandardOpenOption.WRITE, LinkOption.NOFOLLOW_LINKS)) {
                output.write(bytes);
            }
            TransactionSynchronizationManager.registerSynchronization(new TransactionSynchronization() {
                @Override
                public void afterCompletion(int status) {
                    if (status == STATUS_ROLLED_BACK) delete(file);
                }
            });
            return key;
        } catch (IOException | RuntimeException e) {
            if (created) delete(file);
            throw unavailable();
        }
    }

    byte[] read(String key, long size, String expectedHash) {
        Path file = path(key);
        if (!Files.isDirectory(root, LinkOption.NOFOLLOW_LINKS)
                || !Files.isRegularFile(file, LinkOption.NOFOLLOW_LINKS)) throw unavailable();
        try (var stream = Files.newInputStream(file, LinkOption.NOFOLLOW_LINKS)) {
            byte[] bytes = stream.readNBytes(LIMIT + 1);
            if (bytes.length != size || bytes.length > LIMIT || !sha256(bytes).equals(expectedHash)) throw unavailable();
            return bytes;
        } catch (IOException e) {
            throw unavailable();
        }
    }

    static String sha256(byte[] bytes) {
        try {
            return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(bytes));
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException(e);
        }
    }

    private Path path(String key) {
        if (!key.matches("[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")) throw unavailable();
        return root.resolve(key);
    }

    private static void delete(Path file) {
        try {
            Files.deleteIfExists(file);
        } catch (IOException e) {
            LoggerFactory.getLogger(DocumentStorage.class).warn("Could not remove rolled-back document file");
        }
    }

    private static ApiException unavailable() {
        return new ApiException(503, "DOCUMENT_STORAGE_UNAVAILABLE", "원본 파일을 확인할 수 없습니다. 잠시 뒤 다시 시도해 주세요.");
    }
}

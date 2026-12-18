package com.ssafy.scope.document;

import com.ssafy.scope.common.ApiException;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.StandardCharsets;
import java.util.Locale;
import java.util.regex.Pattern;
import org.springframework.web.multipart.MultipartFile;

record DocumentFormat(String name, String mime, byte[] bytes, String hash) {
    private static final Pattern PDF_HEADER = Pattern.compile("\\A%PDF-(?:1\\.[0-7]|2\\.0)[\\r\\n]");
    private static final Pattern PDF_TRAILER = Pattern.compile("startxref\\s+([0-9]{1,10})\\s+%%EOF\\s*\\z");
    private static final Pattern PDF_CROSS_REFERENCE = Pattern.compile("(?:xref\\b|[0-9]+\\s+[0-9]+\\s+obj\\b)");

    static DocumentFormat read(MultipartFile file) {
        String rawName = file.getOriginalFilename();
        if (rawName == null) throw invalid("파일 이름을 확인해 주세요.");
        String name = rawName.strip();
        if (name.isEmpty() || name.length() > 200 || name.contains("/") || name.contains("\\")
                || name.codePoints().anyMatch(c -> Character.isISOControl(c) || Character.getType(c) == Character.FORMAT)) {
            throw invalid("폴더 경로와 제어 문자가 없는 파일 이름을 사용해 주세요.");
        }
        if (file.isEmpty()) throw invalid("빈 파일은 첨부할 수 없습니다.");
        if (file.getSize() > DocumentStorage.LIMIT) throw tooLarge();

        byte[] bytes;
        try (var stream = file.getInputStream()) {
            bytes = stream.readNBytes(DocumentStorage.LIMIT + 1);
        } catch (IOException e) {
            throw invalid("업로드한 파일을 읽을 수 없습니다.");
        }
        if (bytes.length == 0) throw invalid("빈 파일은 첨부할 수 없습니다.");
        if (bytes.length > DocumentStorage.LIMIT) throw tooLarge();

        String lower = name.toLowerCase(Locale.ROOT);
        String declared = file.getContentType();
        String mime = declared == null ? "" : declared.split(";", 2)[0].strip().toLowerCase(Locale.ROOT);
        // Some clients send a generic binary type. The extension and bytes must still agree.
        boolean unspecified = mime.isEmpty() || mime.equals("application/octet-stream");
        if (lower.endsWith(".pdf") && (unspecified || mime.equals("application/pdf")) && pdf(bytes)) {
            return new DocumentFormat(name, "application/pdf", bytes, DocumentStorage.sha256(bytes));
        }
        if (lower.endsWith(".txt") && (unspecified || mime.equals("text/plain"))
                && !hasPdfHeader(bytes) && text(bytes)) {
            return new DocumentFormat(name, "text/plain", bytes, DocumentStorage.sha256(bytes));
        }
        throw new ApiException(415, "UNSUPPORTED_DOCUMENT", "확장자와 파일 형식이 일치하는 PDF 또는 UTF-8 TXT 파일을 첨부해 주세요.");
    }

    private static boolean hasPdfHeader(byte[] bytes) {
        return PDF_HEADER.matcher(new String(bytes, 0, Math.min(20, bytes.length), StandardCharsets.US_ASCII)).find();
    }

    private static boolean pdf(byte[] bytes) {
        if (!hasPdfHeader(bytes)) return false;
        int start = Math.max(0, bytes.length - 2048);
        var tail = PDF_TRAILER.matcher(new String(bytes, start, bytes.length - start, StandardCharsets.ISO_8859_1));
        if (!tail.find()) return false;
        long offset = Long.parseLong(tail.group(1));
        if (offset <= 8 || offset >= start + tail.start()) return false;
        int from = (int) offset;
        return PDF_CROSS_REFERENCE.matcher(new String(bytes, from, Math.min(40, bytes.length - from), StandardCharsets.US_ASCII)).lookingAt();
    }

    private static boolean text(byte[] bytes) {
        try {
            String value = StandardCharsets.UTF_8.newDecoder().decode(ByteBuffer.wrap(bytes)).toString();
            return !value.strip().isEmpty() && value.codePoints().noneMatch(c ->
                    Character.isISOControl(c) && c != '\t' && c != '\r' && c != '\n');
        } catch (CharacterCodingException e) {
            return false;
        }
    }

    private static ApiException tooLarge() {
        return new ApiException(413, "DOCUMENT_TOO_LARGE", "파일은 최대 10MiB까지 첨부할 수 있습니다.");
    }

    private static ApiException invalid(String message) {
        return new ApiException(400, "VALIDATION_FAILED", message);
    }
}

package com.ssafy.scope.document;

import com.ssafy.scope.common.ApiException;
import java.math.BigDecimal;
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import java.util.regex.Pattern;

/** Candidates point into individual source rows. Never join values across rows or decide a winner. */
public record DocumentExtraction(String documentId, String originalName, String mimeType, String sha256,
                                 List<Row> rows, List<Kind> conflicts, List<Kind> undecided) {
    public enum Kind { AMOUNT, PERIOD, INCLUDED, EXCLUDED, DISCUSS }
    public record Candidate(Kind kind, String value, int cell, String quote) {}
    public record Row(int page, int line, String text, List<String> cells, List<Candidate> candidates) {}

    static final int MAX_BYTES = 2 * 1024 * 1024;
    static final int MAX_CHARS = 80_000;
    private static final int MAX_LINES = 1_200;
    private static final int MAX_CANDIDATES = 500;
    private static final Pattern MONEY = Pattern.compile(
        "(?<![\\d,.-])((?:\\d{1,3}(?:,\\d{3}){1,4}|\\d{1,13})(?:\\.\\d{1,2})?)\\s*+(천만|[천만억]?)\\s*+원");
    private static final Pattern PERIOD = Pattern.compile(
        "(?<![\\d,./-])(\\d{1,4})\\s*(영업일|일|주(?:일)?|개월)(?![정요])");
    private static final Pattern DATE_PREFIX = Pattern.compile("(?:\\d{1,2}\\s*월|\\d{4}[./-]\\d{1,2}[./-])\\s*$");
    private static final Pattern SCOPE = Pattern.compile(
        "^(.{1,256}?)(?:은|는|을|를)?\\s*+[:：-]?\\s*+(제외|미포함|포함하지\\s*+않음|포함|(?:별도|추후)?\\s*+협의|보류|미정)[.。]?$");
    private static final Pattern CLAUSE = Pattern.compile("(?<!\\d),|,(?!\\d)|[;；。]|(?<=\\.)\\s+");
    private static final Pattern COLUMNS = Pattern.compile("\\t|\\|");

    static ApiException tooLarge() {
        return new ApiException(413, "EXTRACTION_TOO_LARGE",
            "2MiB, 30쪽, 8만 자 이내의 짧은 문서로 나누어 확인해 주세요.");
    }

    static ApiException unreadable() {
        return new ApiException(422, "DOCUMENT_UNREADABLE",
            "원문을 안전하게 읽을 수 없습니다. 글자를 선택할 수 있는 PDF나 UTF-8 TXT를 사용해 주세요.");
    }

    static DocumentExtraction parse(DocumentMapper.Row document, byte[] bytes) {
        if (bytes.length > MAX_BYTES) throw tooLarge();
        var reader = new Reader();
        switch (document.mimeType()) {
            case "text/plain" -> reader.readText(bytes);
            case "application/pdf" -> PdfDocumentRows.read(bytes, reader);
            default -> throw unreadable();
        }
        return reader.finish(document);
    }

    static final class Reader {
        private final List<Row> rows = new ArrayList<>();
        private final Set<String> amounts = new HashSet<>();
        private final Set<String> periods = new HashSet<>();
        private int charCount;
        private int lineCount;
        private int candidateCount;

        private void readText(byte[] bytes) {
            try {
                String value = StandardCharsets.UTF_8.newDecoder().decode(ByteBuffer.wrap(bytes)).toString();
                if (value.startsWith("\uFEFF")) value = value.substring(1);
                if (value.length() > MAX_CHARS) throw tooLarge();
                int number = 0;
                var lines = value.lines().iterator();
                while (lines.hasNext()) add(1, ++number, lines.next());
            } catch (CharacterCodingException e) {
                throw unreadable();
            }
        }

        void add(int page, int line, String text) {
            charCount += text.length();
            if (charCount > MAX_CHARS || ++lineCount > MAX_LINES || text.length() > 2_000) throw tooLarge();
            if (text.codePoints().anyMatch(c -> (c != '\t' && Character.isISOControl(c))
                    || Character.getType(c) == Character.FORMAT || c == 0xFFFD)) throw unreadable();
            if (text.isBlank()) return;
            String content = text;
            if (content.length() >= 2 && content.startsWith("|") && content.endsWith("|")) {
                content = content.substring(1, content.length() - 1);
            }
            String[] parts = COLUMNS.split(content, -1);
            if (parts.length > 40) throw tooLarge();
            List<String> cells = new ArrayList<>();
            List<Candidate> candidates = new ArrayList<>();
            for (String part : parts) {
                String cell = part.strip();
                cells.add(cell);
                findNumbers(cell, cells.size(), candidates);
                findScope(cell, cells.size(), candidates);
            }
            candidateCount += candidates.size();
            if (candidateCount > MAX_CANDIDATES) throw tooLarge();
            rows.add(new Row(page, line, text, List.copyOf(cells), List.copyOf(candidates)));
        }

        private void findNumbers(String text, int index, List<Candidate> candidates) {
            var amount = MONEY.matcher(text);
            while (amount.find()) {
                String raw = amount.group();
                candidates.add(new Candidate(Kind.AMOUNT, raw, index, raw));
                int power = switch (amount.group(2)) {
                    case "천" -> 3;
                    case "만" -> 4;
                    case "천만" -> 7;
                    case "억" -> 8;
                    default -> 0;
                };
                amounts.add(new BigDecimal(amount.group(1).replace(",", ""))
                    .scaleByPowerOfTen(power).stripTrailingZeros().toPlainString());
            }
            var period = PERIOD.matcher(text);
            while (period.find()) {
                String before = text.substring(Math.max(0, period.start() - 16), period.start());
                if (DATE_PREFIX.matcher(before).find()) continue;
                String raw = period.group();
                candidates.add(new Candidate(Kind.PERIOD, raw, index, raw));
                periods.add(period.group(1) + period.group(2).replace("주일", "주"));
            }
        }

        private static void findScope(String cell, int index, List<Candidate> candidates) {
            for (String clause : CLAUSE.split(cell)) {
                String quote = clause.strip();
                var scope = SCOPE.matcher(quote);
                if (!scope.matches()) continue;
                Kind kind = switch (scope.group(2).replaceAll("\\s+", "")) {
                    case "포함" -> Kind.INCLUDED;
                    case "제외", "미포함", "포함하지않음" -> Kind.EXCLUDED;
                    default -> Kind.DISCUSS;
                };
                String value = scope.group(1).strip();
                if (!value.isEmpty()) candidates.add(new Candidate(kind, value, index, quote));
            }
        }

        private DocumentExtraction finish(DocumentMapper.Row source) {
            if (rows.isEmpty()) throw unreadable();
            var conflicts = new ArrayList<Kind>();
            var undecided = new ArrayList<Kind>();
            if (amounts.size() > 1) conflicts.add(Kind.AMOUNT);
            if (periods.size() > 1) conflicts.add(Kind.PERIOD);
            if (amounts.isEmpty()) undecided.add(Kind.AMOUNT);
            if (periods.isEmpty()) undecided.add(Kind.PERIOD);
            return new DocumentExtraction(Long.toString(source.id()), source.originalName(), source.mimeType(),
                source.sha256(), List.copyOf(rows), List.copyOf(conflicts), List.copyOf(undecided));
        }
    }
}

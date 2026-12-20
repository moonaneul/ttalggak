package com.ssafy.scope.document;

import com.ssafy.scope.common.ApiException;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.LocalDateTime;
import java.util.List;
import org.apache.pdfbox.pdmodel.PDDocument;
import org.apache.pdfbox.pdmodel.PDPage;
import org.apache.pdfbox.pdmodel.PDPageContentStream;
import org.apache.pdfbox.pdmodel.font.PDType0Font;
import org.junit.jupiter.api.Test;

import static com.ssafy.scope.document.DocumentExtraction.Kind.*;
import static org.junit.jupiter.api.Assertions.*;
import static org.junit.jupiter.api.Assumptions.assumeTrue;

class DocumentExtractionTest {
    private static DocumentMapper.Row document(String mime, byte[] bytes) {
        return new DocumentMapper.Row(42, 21, null, "object", "example", mime, bytes.length,
            DocumentStorage.sha256(bytes), LocalDateTime.of(2026, 8, 9, 0, 0), true);
    }

    private static DocumentExtraction text(String input) {
        byte[] bytes = input.getBytes(StandardCharsets.UTF_8);
        return DocumentExtraction.parse(document("text/plain", bytes), bytes);
    }

    @Test
    void scopeAndUnknownFieldsKeepTheirSourceAndDoNotCompleteAnAgreement() {
        String scope = "메뉴 조회 포함, 온라인 결제 제외, 검수는 별도 협의";
        var result = text("\uFEFF설계안\r\n\r\n" + scope);
        assertEquals(List.of(AMOUNT, PERIOD), result.undecided());
        assertTrue(result.conflicts().isEmpty());
        var row = result.rows().getLast();
        assertEquals(3, row.line());
        assertEquals(1, row.page());
        assertEquals(scope, row.text());
        assertEquals(List.of(
            new DocumentExtraction.Candidate(INCLUDED, "메뉴 조회", 1, "메뉴 조회 포함"),
            new DocumentExtraction.Candidate(EXCLUDED, "온라인 결제", 1, "온라인 결제 제외"),
            new DocumentExtraction.Candidate(DISCUSS, "검수", 1, "검수는 별도 협의")
        ), row.candidates());
    }

    @Test
    void noNumericConflictFromDifferentMoneyFormatsOrCalendarDays() {
        var result = text("2027년 3월 13일\n| 용역비 | 1,500,000원 | 21일 |\n책정 금액 150만 원\t기간 21일");
        assertTrue(result.undecided().isEmpty());
        assertTrue(result.conflicts().isEmpty());
        assertTrue(result.rows().getFirst().candidates().isEmpty());
        assertEquals(2, result.rows().get(1).candidates().getFirst().cell());
        assertEquals(3, result.rows().get(1).candidates().getLast().cell());
        assertEquals("1,500,000원", result.rows().get(1).candidates().getFirst().quote());
    }

    @Test
    void validatesBoundariesBeforeReturningAnyPartialResult() {
        for (String value : List.of("a".repeat(2001), "\n".repeat(1201), "x\t".repeat(42),
                "작업 포함\n".repeat(501), "a".repeat(80_001))) {
            assertEquals(413, assertThrows(ApiException.class, () -> text(value)).status);
        }
        for (String value : List.of("\uFEFF", "값\u0000", "방향\u202E변경", "  ")) {
            assertEquals(422, assertThrows(ApiException.class, () -> text(value)).status);
        }
        var invalid = new byte[] {(byte) 0xc3, 0x28};
        assertEquals(422, assertThrows(ApiException.class,
            () -> DocumentExtraction.parse(document("text/plain", invalid), invalid)).status);
    }

    @Test
    void rejectsMalformedAndImagelessEmptyPdfAndPageOverflow() throws Exception {
        byte[] broken = "%PDF-1.4\ninvalid".getBytes(StandardCharsets.US_ASCII);
        assertEquals(422, assertThrows(ApiException.class,
            () -> DocumentExtraction.parse(document("application/pdf", broken), broken)).status);
        for (int count : List.of(1, 31)) {
            try (var pdf = new PDDocument()) {
                for (int i = 0; i < count; i++) pdf.addPage(new PDPage());
                byte[] bytes = save(pdf);
                assertEquals(count == 1 ? 422 : 413, assertThrows(ApiException.class,
                    () -> DocumentExtraction.parse(document("application/pdf", bytes), bytes)).status);
            }
        }
    }

    @Test
    void readsRealPdfWithKoreanTextAndTableAcrossPages() throws Exception {
        // Generate the synthetic document locally. No proprietary font or original document is distributed.
        Path fontPath = Path.of(System.getProperty("test.korean.font", "C:/Windows/Fonts/malgun.ttf"));
        assumeTrue(Files.isRegularFile(fontPath), "Supply -Dtest.korean.font for this Korean PDF fixture");
        try (var pdf = new PDDocument()) {
            var font = PDType0Font.load(pdf, fontPath.toFile());
            var first = new PDPage();
            pdf.addPage(first);
            try (var page = new PDPageContentStream(pdf, first)) {
                write(page, font, 30, 690, "개발비 150만 원, 기간 30일");
            }
            var second = new PDPage();
            pdf.addPage(second);
            try (var page = new PDPageContentStream(pdf, second)) {
                page.addRect(30, 630, 330, 70);
                page.moveTo(30, 665); page.lineTo(360, 665);
                page.moveTo(200, 630); page.lineTo(200, 700);
                page.stroke();
                write(page, font, 40, 680, "개발비");
                write(page, font, 210, 680, "기간");
                write(page, font, 40, 642, "180만 원");
                write(page, font, 210, 642, "45일");
            }
            byte[] bytes = save(pdf);
            var result = DocumentExtraction.parse(document("application/pdf", bytes), bytes);
            assertEquals(List.of(AMOUNT, PERIOD), result.conflicts());
            assertTrue(result.undecided().isEmpty());
            assertEquals(3, result.rows().size());
            var a = result.rows().getFirst();
            var b = result.rows().getLast();
            assertEquals(1, a.page());
            assertEquals(1, a.line());
            assertEquals(List.of("150만 원", "30일"), a.candidates().stream().map(c -> c.value()).toList());
            assertEquals(2, b.page());
            assertEquals(2, b.line());
            assertEquals(List.of("180만 원", "45일"), b.cells());
            assertEquals(List.of(
                new DocumentExtraction.Candidate(AMOUNT, "180만 원", 1, "180만 원"),
                new DocumentExtraction.Candidate(PERIOD, "45일", 2, "45일")
            ), b.candidates());
        }
    }

    private static void write(PDPageContentStream page, PDType0Font font, int x, int y, String value)
            throws IOException {
        page.beginText();
        page.setFont(font, 12);
        page.newLineAtOffset(x, y);
        page.showText(value);
        page.endText();
    }

    private static byte[] save(PDDocument pdf) throws IOException {
        var output = new ByteArrayOutputStream();
        pdf.save(output);
        return output.toByteArray();
    }

}

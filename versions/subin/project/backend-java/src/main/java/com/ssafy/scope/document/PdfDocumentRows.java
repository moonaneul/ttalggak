package com.ssafy.scope.document;

import com.ssafy.scope.common.ApiException;
import java.io.IOException;
import java.io.Writer;
import java.util.List;
import org.apache.pdfbox.contentstream.operator.Operator;
import org.apache.pdfbox.cos.COSBase;
import org.apache.pdfbox.io.MemoryUsageSetting;
import org.apache.pdfbox.io.RandomAccessReadBuffer;
import org.apache.pdfbox.pdfparser.PDFParser;
import org.apache.pdfbox.pdmodel.PDPage;
import org.apache.pdfbox.text.PDFTextStripper;
import org.apache.pdfbox.text.TextPosition;

/** Text PDFs only. Column numbers describe visible text runs separated by wide gaps or delimiters. */
final class PdfDocumentRows extends PDFTextStripper {
    private final DocumentExtraction.Reader rows;
    private final StringBuilder line = new StringBuilder();
    private int lineNumber;
    private int glyphs;
    private int operators;
    private TextPosition last;
    private boolean wordBreak;

    private PdfDocumentRows(DocumentExtraction.Reader rows) {
        this.rows = rows;
        setSortByPosition(true);
        setShouldSeparateByBeads(false);
    }

    static void read(byte[] bytes, DocumentExtraction.Reader rows) {
        var cache = MemoryUsageSetting.setupMainMemoryOnly(16L * 1024 * 1024);
        try (var input = new RandomAccessReadBuffer(bytes);
             var pdf = new PDFParser(input, "", null, null, cache.streamCache).parse(false)) {
            int pages = pdf.getNumberOfPages();
            if (pages > 30) throw DocumentExtraction.tooLarge();
            if (pages < 1 || pdf.isEncrypted() || !pdf.getCurrentAccessPermission().canExtractContent()) {
                throw DocumentExtraction.unreadable();
            }
            var reader = new PdfDocumentRows(rows);
            reader.writeText(pdf, Writer.nullWriter());
            if (reader.glyphs == 0) throw DocumentExtraction.unreadable();
        } catch (ApiException e) {
            throw e;
        } catch (IOException | RuntimeException e) {
            throw DocumentExtraction.unreadable();
        }
    }

    @Override
    protected void processOperator(Operator operator, List<COSBase> operands) throws IOException {
        if (++operators > 160_000) throw DocumentExtraction.tooLarge();
        super.processOperator(operator, operands);
    }

    @Override
    protected void processTextPosition(TextPosition position) {
        if (++glyphs > DocumentExtraction.MAX_CHARS) throw DocumentExtraction.tooLarge();
        var mode = getGraphicsState().getTextState().getRenderingMode();
        if (!mode.isFill() && !mode.isStroke()) return;
        super.processTextPosition(position);
    }

    @Override
    protected void startPage(PDPage page) throws IOException {
        if (getCurrentPageNo() > 30) throw DocumentExtraction.tooLarge();
        super.startPage(page);
        lineNumber = 0;
    }

    @Override
    protected void writeString(String text, List<TextPosition> positions) {
        if (positions.isEmpty() || text.isEmpty()) return;
        var first = positions.getFirst();
        if (last != null) {
            float gap = first.getXDirAdj() - last.getXDirAdj() - last.getWidthDirAdj();
            if (gap > Math.max(10f, 2.5f * last.getWidthOfSpace())) line.append('\t');
            else if (wordBreak) line.append(' ');
        }
        line.append(text);
        if (line.length() > 2_000) throw DocumentExtraction.tooLarge();
        last = positions.getLast();
        wordBreak = false;
    }

    @Override
    protected void writeWordSeparator() {
        wordBreak = true;
    }

    @Override
    protected void writeLineSeparator() {
        if (!line.isEmpty()) rows.add(getCurrentPageNo(), ++lineNumber, line.toString());
        line.setLength(0);
        last = null;
        wordBreak = false;
    }

    @Override
    protected void endPage(PDPage page) throws IOException {
        writeLineSeparator();
        super.endPage(page);
    }
}

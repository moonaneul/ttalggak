import Foundation
import CoreGraphics
import CoreText
import PDFKit

// Draw the submission ERD from the database metadata snapshot without contacting a database.
struct Inventory: Decodable {
    let table_count: Int
    let foreign_key_count: Int
    let tables: [String: Table]
}
struct Table: Decodable {
    let columns: [Column]
    let indexes: [Index]
    let foreign_keys: [ForeignKey]
}
struct Column: Decodable {
    let name: String
    let type: String
    let nullable: Bool
}
struct Index: Decodable {
    let name: String
    let unique: Bool
    let columns: [String]
}
struct ForeignKey: Decodable {
    let name: String
    let parent: String
    let columns: [String]
    let parent_columns: [String]
}
struct Domain {
    let name: String
    let tables: [String]
}
let domains = [
    Domain(name: "회원·인증·개인정보", tables: ["members", "consent_events", "member_social_accounts", "auth_token_sessions", "auth_refresh_credentials", "member_withdrawal_requests", "privacy_retention_reviews", "notifications"]),
    Domain(name: "개발자 프로필·참고 사례", tables: ["developer_profiles", "skills", "profile_skills", "developer_experiences", "reference_sources", "reference_documents", "reference_import_batches", "reference_projects", "reference_evidence_links"]),
    Domain(name: "의뢰 초안·공고·초대", tables: ["project_drafts", "postings", "posting_revisions", "posting_items", "invitations", "direct_invitation_bases", "recommendation_candidates"]),
    Domain(name: "지원서·질문·선정·프로젝트", tables: ["applications", "application_revisions", "application_item_answers", "clarification_threads", "clarification_replies", "selection_offers", "workspaces", "workspace_members", "messages"]),
    Domain(name: "계약·검수 기준", tables: ["agreement_revisions", "requirements", "revision_requirements", "revision_item_origins", "acceptance_criteria", "payment_terms", "proposals", "proposal_decisions"]),
    Domain(name: "변경 요청·문서·AI", tables: ["work_requests", "request_targets", "documents", "document_chunks", "document_grants", "revision_documents", "ai_runs", "ai_request_snapshots", "consultation_turns"]),
    Domain(name: "납품·재납품·검수 도움", tables: ["deliveries", "delivery_artifacts", "developer_checks", "delivery_corrections", "inspections", "inspection_results", "inspection_help_requests", "inspection_help_items", "inspection_help_responses"]),
    Domain(name: "정산·프로젝트 완료", tables: ["settlements", "payment_records", "payment_receipt_events", "completion_snapshots"]),
    Domain(name: "운영·감사·신고", tables: ["reports", "admin_actions", "audit_events", "idempotency_keys", "request_quotas"]),
]
let args = CommandLine.arguments
precondition(args.count == 3 || args.count == 4, "Usage: swift export_submission_erd_pdf.swift schema-inventory.json ERD.pdf [preview-directory]")
let inventory = try JSONDecoder().decode(Inventory.self, from: Data(contentsOf: URL(fileURLWithPath: args[1])))
let orderedTables = domains.flatMap(\.tables)
precondition(Set(orderedTables) == Set(inventory.tables.keys) && orderedTables.count == inventory.table_count, "Domain groups must cover each table exactly once")
let relations = orderedTables.flatMap { child in inventory.tables[child]!.foreign_keys.map { (child, $0) } }
precondition(relations.count == inventory.foreign_key_count)
let columnCount = inventory.tables.values.reduce(0) { $0 + $1.columns.count }

let width: CGFloat = 1190.55
let height: CGFloat = 841.89
let margin: CGFloat = 42
let ink = CGColor(red: 0.12, green: 0.17, blue: 0.23, alpha: 1)
let muted = CGColor(red: 0.35, green: 0.40, blue: 0.46, alpha: 1)
let border = CGColor(red: 0.79, green: 0.81, blue: 0.83, alpha: 1)
let soft = CGColor(red: 0.96, green: 0.96, blue: 0.97, alpha: 1)
let accent = CGColor(red: 0.89, green: 0.29, blue: 0.08, alpha: 1)
let tint = CGColor(red: 1, green: 0.94, blue: 0.90, alpha: 1)
let white = CGColor(red: 1, green: 1, blue: 1, alpha: 1)
let dictionaryGroups = domains.flatMap { domain in stride(from: 0, to: domain.tables.count, by: 4).map { (domain.name, Array(domain.tables[$0..<min($0 + 4, domain.tables.count)])) } }
let registryRows = 26
let totalPages = 1 + domains.count + dictionaryGroups.count + (relations.count + registryRows - 1) / registryRows
let destination = URL(fileURLWithPath: args[2])
var media = CGRect(x: 0, y: 0, width: width, height: height)
guard let pdf = CGContext(destination as CFURL, mediaBox: &media, [kCGPDFContextTitle: "딸깍 최종 물리 ERD", kCGPDFContextAuthor: "4팀 신수빈·문하늘"] as CFDictionary) else { fatalError("Cannot create PDF") }
var page = 0

func topRect(_ x: CGFloat, _ y: CGFloat, _ w: CGFloat, _ h: CGFloat) -> CGRect {
    CGRect(x: x, y: height - y - h, width: w, height: h)
}
func rect(_ x: CGFloat, _ y: CGFloat, _ w: CGFloat, _ h: CGFloat, _ fill: CGColor, stroke: CGColor? = nil) {
    let r = topRect(x, y, w, h)
    pdf.setFillColor(fill); pdf.fill(r)
    if let stroke = stroke { pdf.setStrokeColor(stroke); pdf.setLineWidth(0.75); pdf.stroke(r) }
}
func line(_ x1: CGFloat, _ y1: CGFloat, _ x2: CGFloat, _ y2: CGFloat, _ color: CGColor = border, _ weight: CGFloat = 0.7) {
    pdf.setStrokeColor(color); pdf.setLineWidth(weight)
    pdf.move(to: CGPoint(x: x1, y: height - y1)); pdf.addLine(to: CGPoint(x: x2, y: height - y2)); pdf.strokePath()
}
// Use vector glyph outlines for visible text. Some PDF readers cannot render
// the system CJK font subsets emitted by Quartz; keep the text layer for search.
func drawGlyphOutlines(_ line: CTLine, at baseline: CGPoint, color: CGColor) {
    let outlines = CGMutablePath()
    for run in CTLineGetGlyphRuns(line) as! [CTRun] {
        let count = CTRunGetGlyphCount(run)
        guard count > 0 else { continue }
        let attributes = CTRunGetAttributes(run) as NSDictionary
        let font = attributes[kCTFontAttributeName] as! CTFont
        var glyphs = [CGGlyph](repeating: 0, count: count)
        var positions = [CGPoint](repeating: .zero, count: count)
        CTRunGetGlyphs(run, CFRangeMake(0, count), &glyphs)
        CTRunGetPositions(run, CFRangeMake(0, count), &positions)
        for (glyph, position) in zip(glyphs, positions) {
            if let path = CTFontCreatePathForGlyph(font, glyph, nil) {
                outlines.addPath(path, transform: CGAffineTransform(translationX: baseline.x + position.x, y: baseline.y + position.y))
            }
        }
    }
    pdf.saveGState()
    pdf.setFillColor(color)
    pdf.addPath(outlines)
    pdf.fillPath()
    pdf.restoreGState()
}

func text(_ value: String, _ x: CGFloat, _ y: CGFloat, _ size: CGFloat = 12, _ color: CGColor = ink, bold: Bool = false, mono: Bool = false, maxWidth: CGFloat = 0) {
    let fontName = mono ? (bold ? "Menlo-Bold" : "Menlo-Regular") : (bold ? "AppleSDGothicNeo-Bold" : "AppleSDGothicNeo-Regular")
    var actualSize = size
    func makeLine() -> CTLine {
        let font = CTFontCreateWithName(fontName as CFString, actualSize, nil)
        let attributes: [NSAttributedString.Key: Any] = [NSAttributedString.Key(kCTFontAttributeName as String): font, NSAttributedString.Key(kCTForegroundColorAttributeName as String): color]
        return CTLineCreateWithAttributedString(NSAttributedString(string: value, attributes: attributes))
    }
    var rendered = makeLine()
    if maxWidth > 0 {
        let measured = CGFloat(CTLineGetTypographicBounds(rendered, nil, nil, nil))
        if measured > maxWidth {
            actualSize *= maxWidth / measured
            rendered = makeLine()
        }
    }
    let baseline = CGPoint(x: x, y: height - y - actualSize)
    pdf.saveGState()
    pdf.setTextDrawingMode(.invisible)
    pdf.textMatrix = .identity
    pdf.textPosition = baseline
    CTLineDraw(rendered, pdf)
    pdf.restoreGState()
    drawGlyphOutlines(rendered, at: baseline, color: color)
}
func begin(_ label: String, _ title: String, _ subtitle: String) {
    page += 1; pdf.beginPDFPage(nil); rect(0, 0, width, height, white)
    rect(margin, 32, 4, 58, accent)
    text(label, margin + 14, 31, 11, accent, bold: true)
    text(title, margin + 14, 47, 25, ink, bold: true)
    text(subtitle, margin + 14, 82, 12, muted)
    line(margin, 109, width - margin, 109)
    line(margin, height - 39, width - margin, height - 39)
    text("딸깍  |  SSAFY 16기 광주 4반 4팀  |  2026.12.18", margin, height - 29, 10, muted)
    text("\(page) / \(totalPages)", width - margin - 58, height - 29, 10, muted)
}
func end() { pdf.endPDFPage() }
func primary(_ name: String) -> [String] {
    inventory.tables[name]!.indexes.first { $0.name == "PRIMARY" }?.columns ?? []
}
func arrow(_ from: CGRect, _ to: CGRect) {
    let dx = to.midX - from.midX, dy = to.midY - from.midY
    let fromScale = min(abs(dx) > 0 ? from.width / 2 / abs(dx) : .infinity, abs(dy) > 0 ? from.height / 2 / abs(dy) : .infinity)
    let toScale = min(abs(dx) > 0 ? to.width / 2 / abs(dx) : .infinity, abs(dy) > 0 ? to.height / 2 / abs(dy) : .infinity)
    let start = CGPoint(x: from.midX + dx * fromScale, y: from.midY + dy * fromScale)
    let target = CGPoint(x: to.midX - dx * toScale, y: to.midY - dy * toScale)
    line(start.x, start.y, target.x, target.y, muted, 1.1)
    let angle = atan2(target.y - start.y, target.x - start.x)
    for delta in [CGFloat.pi / 5, -CGFloat.pi / 5] {
        line(target.x, target.y, target.x - 7 * cos(angle + delta), target.y - 7 * sin(angle + delta), muted, 1.1)
    }
}

begin("DATABASE DESIGN", "딸깍 최종 물리 ERD", "현재 공통 MySQL 8.4 스키마와 실행 DB의 메타데이터 기준")
for (i, statistic) in [("\(inventory.table_count)", "공통 테이블"), ("\(columnCount)", "컬럼"), ("\(relations.count)", "외래 키 제약")].enumerated() {
    let x = margin + CGFloat(i) * 374
    rect(x, 136, 356, 101, tint)
    text(statistic.0, x + 16, 148, 35, accent, bold: true)
    text(statistic.1, x + 16, 200, 15, ink, bold: true)
}
text("업무 영역별 관계도", margin, 271, 19, ink, bold: true)
for (i, domain) in domains.enumerated() {
    let x = margin + CGFloat(i % 3) * 374
    let y = 310 + CGFloat(i / 3) * 80
    rect(x, y, 356, 65, soft)
    text(String(format: "%02d", i + 1), x + 12, y + 10, 12, accent, bold: true)
    text(domain.name, x + 46, y + 9, 16, ink, bold: true)
    text("테이블 \(domain.tables.count)개 · 관계도 \(i + 2)쪽", x + 46, y + 34, 12, muted)
}
text("읽는 방법", margin, 570, 17, ink, bold: true)
text("화살표는 참조하는 테이블에서 참조 대상 테이블로 향합니다. 동일 두 테이블 사이의 여러 FK는 관계도에서 한 화살표로 표시합니다.", margin, 603, 13, muted, maxWidth: width - 2 * margin)
text("그룹 밖 관계와 복합 외래 키의 각 컬럼은 마지막 외래 키 제약 목록에서 확인할 수 있습니다.", margin, 628, 13, muted)
text("컬럼 사전은 PK·FK·단일 UNIQUE와 NULL 허용 여부를 포함합니다. 복합 키는 원문 schema.sql 및 스키마 사전을 함께 확인합니다.", margin, 653, 13, muted, maxWidth: width - 2 * margin)
text("후기 시연용 project_feedback은 공통 스키마에서 분리되어 있습니다. 실제 사용자 레코드와 접속 자격은 문서에 포함하지 않습니다.", margin, 691, 12, muted, maxWidth: width - 2 * margin)
end()

for (number, domain) in domains.enumerated() {
    let members = Set(domain.tables)
    let local = relations.filter { members.contains($0.0) && members.contains($0.1.parent) && $0.0 != $0.1.parent }
    let otherCount = relations.filter { members.contains($0.0) && !members.contains($0.1.parent) }.count
    var pairs = [(String, String)]()
    var seen = Set<String>()
    for (child, fk) in local where seen.insert(child + ":" + fk.parent).inserted { pairs.append((child, fk.parent)) }
    begin("ERD \(String(format: "%02d", number + 1))", domain.name, "테이블 \(domain.tables.count)개 · 내부 외래 키 \(local.count)개 · 영역 밖 참조 \(otherCount)개")
    let cols = 3
    let boxWidth = CGFloat(320), boxHeight = CGFloat(112)
    let gap = (width - 2 * margin - CGFloat(cols) * boxWidth) / CGFloat(cols - 1)
    var boxes: [String: CGRect] = [:]
    for (i, name) in domain.tables.enumerated() {
        let x = margin + CGFloat(i % cols) * (boxWidth + gap), y = 137 + CGFloat(i / cols) * 141
        boxes[name] = CGRect(x: x, y: y, width: boxWidth, height: boxHeight)
    }
    for (child, parent) in pairs { arrow(boxes[child]!, boxes[parent]!) }
    for name in domain.tables {
        let b = boxes[name]!, table = inventory.tables[name]!
        rect(b.minX, b.minY, b.width, b.height, white, stroke: border)
        rect(b.minX, b.minY, b.width, 30, soft)
        text(name, b.minX + 9, b.minY + 8, 13, ink, bold: true, mono: true, maxWidth: b.width - 18)
        text("PK  " + (primary(name).isEmpty ? "-" : primary(name).joined(separator: ", ")), b.minX + 9, b.minY + 37, 11, accent, mono: true, maxWidth: b.width - 18)
        let referenced = Array(Set(table.foreign_keys.map(\.parent))).sorted()
        let names = referenced.prefix(3).joined(separator: ", ") + (referenced.count > 3 ? " +\(referenced.count - 3)" : "")
        text("FK  " + (names.isEmpty ? "-" : names), b.minX + 9, b.minY + 58, 10.5, ink, mono: true, maxWidth: b.width - 18)
        text("컬럼 \(table.columns.count)개 · FK \(table.foreign_keys.count)개", b.minX + 9, b.minY + 84, 10.5, muted)
    }
    let bottom = 580.0
    line(margin, bottom, width - margin, bottom)
    text("영역 내부 연결", margin, bottom + 12, 14, ink, bold: true)
    for (i, pair) in pairs.enumerated() {
        let x = margin + CGFloat(i % 3) * 374, y = bottom + 37 + CGFloat(i / 3) * 23
        text(pair.0 + "  →  " + pair.1, x, y, 10, muted, mono: true, maxWidth: 360)
    }
    if pairs.isEmpty { text("영역 내부 연결 없음. 영역 밖 참조는 외래 키 제약 목록을 확인하세요.", margin, bottom + 38, 12, muted) }
    text("전체 참조 컬럼 및 제약 이름은 외래 키 제약 목록에 기재했습니다.", margin, 751, 11, muted)
    end()
}

for (name, names) in dictionaryGroups {
    begin("COLUMN DICTIONARY", "테이블·컬럼 사전", name + "  |  PK: 기본 키, FK: 외래 키, UK: 단일 UNIQUE, NULL: 허용 여부")
    let cardWidth = (width - 2 * margin - 20) / 2
    let cardHeight: CGFloat = 321
    for (i, tableName) in names.enumerated() {
        let x = margin + CGFloat(i % 2) * (cardWidth + 20), y = 129 + CGFloat(i / 2) * 332
        let table = inventory.tables[tableName]!
        let pk = Set(primary(tableName))
        let fk = Set(table.foreign_keys.flatMap(\.columns))
        let uk = Set(table.indexes.filter { $0.unique && $0.columns.count == 1 && $0.name != "PRIMARY" }.flatMap(\.columns))
        rect(x, y, cardWidth, cardHeight, white, stroke: border)
        rect(x, y, cardWidth, 27, soft)
        text(tableName, x + 9, y + 6, 13.5, ink, bold: true, mono: true, maxWidth: cardWidth - 18)
        let labels = [(9.0, "컬럼"), (252.0, "데이터 타입"), (410.0, "키"), (485.0, "NULL")]
        for (offset, label) in labels { text(label, x + offset, y + 33, 10.5, muted, bold: true) }
        line(x + 8, y + 47, x + cardWidth - 8, y + 47)
        let rowHeight = min(CGFloat(16), (cardHeight - 53) / CGFloat(table.columns.count))
        for (j, column) in table.columns.enumerated() {
            let ty = y + 49 + CGFloat(j) * rowHeight
            if j % 2 == 0 { rect(x + 4, ty, cardWidth - 8, rowHeight, soft) }
            let flags = [pk.contains(column.name) ? "PK" : nil, fk.contains(column.name) ? "FK" : nil, uk.contains(column.name) ? "UK" : nil].compactMap { $0 }.joined(separator: ",")
            text(column.name, x + 9, ty + 1, 10.3, ink, mono: true, maxWidth: 236)
            text(column.type, x + 252, ty + 1, 10.3, muted, mono: true, maxWidth: 151)
            text(flags.isEmpty ? "-" : flags, x + 410, ty + 1, 10.3, accent, mono: true, maxWidth: 68)
            text(column.nullable ? "Y" : "N", x + 485, ty + 1, 10.3, ink, mono: true)
        }
    }
    end()
}

for start in stride(from: 0, to: relations.count, by: registryRows) {
    let endIndex = min(start + registryRows, relations.count)
    begin("FOREIGN KEY REGISTRY", "외래 키 제약 목록", "\(start + 1)–\(endIndex) / \(relations.count)개  |  참조 컬럼은 복합 키의 순서대로 표기")
    let columns: [CGFloat] = [margin + 9, margin + 62, margin + 363, margin + 659]
    rect(margin, 130, width - 2 * margin, 30, soft)
    for (i, label) in ["번호", "참조 테이블 / 컬럼", "참조 대상 / 컬럼", "제약 이름"].enumerated() { text(label, columns[i], 137, 12, ink, bold: true) }
    for (index, relation) in relations[start..<endIndex].enumerated() {
        let (child, fk) = relation
        let y = CGFloat(164 + index * 23)
        if index % 2 == 0 { rect(margin, y, width - 2 * margin, 23, soft) }
        text("\(start + index + 1)", columns[0], y + 2, 10.5, muted, mono: true)
        text(child, columns[1], y + 1, 9.5, ink, bold: true, mono: true, maxWidth: 290)
        text(fk.columns.joined(separator: ", "), columns[1], y + 12, 9.2, muted, mono: true, maxWidth: 290)
        text(fk.parent, columns[2], y + 1, 9.5, ink, bold: true, mono: true, maxWidth: 285)
        text(fk.parent_columns.joined(separator: ", "), columns[2], y + 12, 9.2, muted, mono: true, maxWidth: 285)
        text(fk.name, columns[3], y + 6, 9.8, ink, mono: true, maxWidth: width - margin - columns[3] - 8)
    }
    end()
}
precondition(page == totalPages)
pdf.closePDF()

guard let document = PDFDocument(url: destination), document.pageCount == totalPages else { fatalError("PDF page count mismatch") }
let extracted = (0..<document.pageCount).compactMap { document.page(at: $0)?.string }.joined(separator: "\n")
precondition(extracted.contains("딸깍 최종 물리 ERD") && orderedTables.allSatisfy { extracted.contains($0) }, "PDF text coverage mismatch")
if args.count == 4 {
    let previews = URL(fileURLWithPath: args[3], isDirectory: true)
    try FileManager.default.createDirectory(at: previews, withIntermediateDirectories: true)
    for ix in 0..<document.pageCount {
        let image = document.page(at: ix)!.thumbnail(of: CGSize(width: 1191, height: 842), for: .mediaBox)
        guard let tiff = image.tiffRepresentation, let bitmap = NSBitmapImageRep(data: tiff), let png = bitmap.representation(using: .png, properties: [:]) else { fatalError("Cannot render PDF page") }
        try png.write(to: previews.appendingPathComponent(String(format: "page-%02d.png", ix + 1)))
    }
}
print("Generated \(document.pageCount) pages; verified \(orderedTables.count) tables, \(columnCount) columns, \(relations.count) foreign keys.")

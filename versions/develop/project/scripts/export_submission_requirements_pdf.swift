import Foundation
import CoreGraphics
import CoreText
import PDFKit

// Render the current requirements and trace without changing their source records.
struct RequirementFile: Decodable { let requirements: [Requirement] }
struct Requirement: Decodable {
    let id: String
    let title: String
    let type: String
    let team_priority: String
    let category: String
    let actors: [String]
    let preconditions: String
    let behavior: String
    let acceptance_criteria: [Criterion]
}
struct Criterion: Decodable { let id: String; let expected: String }
struct TraceFile: Decodable { let requirements: [Trace] }
struct Trace: Decodable {
    let id: String
    let screens: [String]
    let use_cases: [String]
    let apis: [Route]
    let runtime_api_candidates: [Route]
}
struct Route: Decodable {
    let method: String
    let path: String
    let java_controllers: [String]
    var display: String { "\(method) \(path)" }
}
struct Compliance: Decodable {
    let features: [Official]
    let nonfunctional: [Official]
}
struct Official: Decodable {
    let id: String
    let title: String?
    let requirements: [String]
    let status: String
}
struct Paragraph {
    let text: String
    let size: CGFloat
    let color: CGColor
    let bold: Bool
    let gap: CGFloat
}
struct Card { let paragraphs: [Paragraph] }
struct DetailPage { let category: String; var cards: [Card] }

let args = CommandLine.arguments
precondition(args.count == 5 || args.count == 6, "Usage: swift export_submission_requirements_pdf.swift requirements.json trace.json ssafy-compliance.json requirements.pdf [preview-directory]")
func decode<T: Decodable>(_ type: T.Type, _ path: String) throws -> T {
    try JSONDecoder().decode(type, from: Data(contentsOf: URL(fileURLWithPath: path)))
}
let requirements = try decode(RequirementFile.self, args[1]).requirements
let trace = try decode(TraceFile.self, args[2]).requirements
let official = try decode(Compliance.self, args[3])
let criteria = requirements.flatMap(\.acceptance_criteria)
let ids = requirements.map(\.id)
precondition(Set(ids).count == ids.count && Set(ids) == Set(trace.map(\.id)))
precondition(Set(criteria.map(\.id)).count == criteria.count)
let traceByID = Dictionary(uniqueKeysWithValues: trace.map { ($0.id, $0) })
let officialRows = official.features + official.nonfunctional
precondition(officialRows.allSatisfy { Set($0.requirements).isSubset(of: Set(ids)) })

let ink = CGColor(red: 0.12, green: 0.17, blue: 0.23, alpha: 1)
let muted = CGColor(red: 0.35, green: 0.40, blue: 0.46, alpha: 1)
let accent = CGColor(red: 0.89, green: 0.29, blue: 0.08, alpha: 1)
let border = CGColor(red: 0.80, green: 0.83, blue: 0.86, alpha: 1)
let soft = CGColor(red: 0.96, green: 0.96, blue: 0.97, alpha: 1)
let white = CGColor(red: 1, green: 1, blue: 1, alpha: 1)
let width: CGFloat = 595.28, height: CGFloat = 841.89, margin: CGFloat = 40
let innerWidth = width - 2 * margin
let cardInset: CGFloat = 12
let cardWidth = innerWidth - 2 * cardInset
let contentTop: CGFloat = 108, contentBottom: CGFloat = 790
let cardGap: CGFloat = 13

func paragraph(_ value: String, _ size: CGFloat = 11.2, color: CGColor = ink, bold: Bool = false, gap: CGFloat = 5) -> Paragraph {
    Paragraph(text: value, size: size, color: color, bold: bold, gap: gap)
}
func attributed(_ p: Paragraph) -> NSAttributedString {
    let font = CTFontCreateWithName((p.bold ? "AppleSDGothicNeo-Bold" : "AppleSDGothicNeo-Regular") as CFString, p.size, nil)
    var spacing: CGFloat = 2.2
    let style = withUnsafePointer(to: &spacing) { value in
        var setting = CTParagraphStyleSetting(spec: .lineSpacingAdjustment, valueSize: MemoryLayout<CGFloat>.size, value: value)
        return CTParagraphStyleCreate(&setting, 1)
    }
    return NSAttributedString(string: p.text, attributes: [
        NSAttributedString.Key(kCTFontAttributeName as String): font,
        NSAttributedString.Key(kCTForegroundColorAttributeName as String): p.color,
        NSAttributedString.Key(kCTParagraphStyleAttributeName as String): style
    ])
}
func measure(_ p: Paragraph, _ availableWidth: CGFloat) -> CGFloat {
    let text = attributed(p)
    let setter = CTFramesetterCreateWithAttributedString(text)
    return ceil(CTFramesetterSuggestFrameSizeWithConstraints(setter, CFRangeMake(0, text.length), nil, CGSize(width: availableWidth, height: 10000), nil).height) + 3
}
func cardHeight(_ card: Card) -> CGFloat {
    2 * cardInset + card.paragraphs.reduce(0) { $0 + measure($1, cardWidth) + $1.gap }
}
func unique(_ values: [String]) -> [String] {
    var seen = Set<String>()
    return values.filter { seen.insert($0).inserted }
}

// Recent explicit decisions and scoped verification from REQUIREMENTS.md and PROGRESS.md.
let notes = [
    "FR-01": "통합 일반 가입과 세션 보호를 유지한다. R-10에 따라 기존 회원의 소셜 계정 연결·로그인을 지원한다. 소셜 실계정 검증과 전체 인수는 구분한다.",
    "FR-03": "기능 항목 없이 제외 항목만 있는 초안은 공개 모집을 시작할 수 없다. 등록 후 공고 상세로 이동한다.",
    "FR-05": "지원자가 없는 공고의 삭제와 지원 이력이 있는 공고의 모집 취소를 구분하며, 계약이 체결된 공고는 계약 근거를 보존한다. 학교의 논리 삭제 인정 여부는 최종 확인한다.",
    "FR-13": "2026-12-18 사용자 확인: 개발자 개정안을 거절한 의뢰인도 수정안을 제안할 수 있다. 상대방이 동일 버전에 동의할 때 확정한다.",
    "FR-23": "계정 식별자는 유지하며 허용된 회원정보를 수정한다. 진행 계약과 탈퇴 이후 필요한 기록·개인정보 보존 정책을 구분한다.",
    "FR-25": "2026-12-18 사용자 확인: 직접 초대는 의뢰인 발신, 개발자 수신으로 유지한다. 수락 전에는 제목과 초대자·역할을 표시한다.",
    "FR-26": "독립 추출 프리뷰와 공유 규격 존재. 서비스용 EXTRACT 결과 API·화면 연결은 공동 AI 작업에서 확인할 범위다.",
    "FR-27": "실제 상담·답변·재상담과 동의 철회를 확인했다. 이미 답한 조건을 재질문하거나 제외 범위를 재제안한 모델 사례는 개선 대상이다.",
    "FR-28": "실제 추천과 지원 요청 출처·응답 기한을 5173에서 확인했다. 권한·기한 경계의 전체 회귀는 공동 통합판에서 확인한다.",
    "FR-29": "실제 Java·MySQL·Vue·Qwen 비교 시나리오 통과(하늘 5681438 / 수빈 71cc9a3). 조건 충돌, 일부 누락, 미기재, 명시 제외와 제3자 접근 차단·원본 보존을 확인했다.",
    "FR-30": "실제 AI 검수 안내에서 계약 항목·예상 결과를 연결하고 수동 검수·도움 요청을 확인했다. 사용자 판단으로 검수 결과를 기록한다.",
    "FR-34": "증빙 보완과 재납품·도움 답변을 구분하며 검수 원본과 이전 관찰 이력을 유지한다.",
    "FR-35": "수령 확인된 외부 지급액과 확정 총액을 기준으로 잔액을 계산하며 미확인 지급·입금 재확인 요청이 있을 때 완료 처리를 차단한다.",
    "NFR-07": "신규 MySQL 8.4.13.1에 제출용 DDL과 기준 데이터를 적용했다. 68개 테이블, 69개 트리거, 176개 외래 키와 실제 비교 시나리오를 검증했다.",
    "NFR-10": "개인정보 보존 기간과 실제 거래 유형별 법적 기한은 팀 운영 정책에서 확정할 항목으로 남아 있다."
]
func card(for requirement: Requirement) -> Card {
    let linked = traceByID[requirement.id]!
    let officialIDs = officialRows.filter { $0.requirements.contains(requirement.id) }.map(\.id)
    let routes = linked.apis + linked.runtime_api_candidates
    let implemented = unique(routes.filter { !$0.java_controllers.isEmpty }.map(\.display))
    let planned = unique(routes.filter { $0.java_controllers.isEmpty }.map(\.display)).filter { !implemented.contains($0) }
    let behavior = requirement.id == "FR-25"
        ? "의뢰인이 알고 있는 개발자를 지정해 초대합니다. 상대는 초대의 역할·내용을 확인하고 수락하거나 거절합니다. 수락한 뒤 공동 공간에서 작업 조건을 합의합니다."
        : requirement.behavior
    var lines = [
        paragraph("\(requirement.id)   \(requirement.title)", 15, bold: true, gap: 5),
        paragraph("우선순위 \(requirement.team_priority)  |  행위자 \(requirement.actors.joined(separator: ", "))  |  공식 \(officialIDs.isEmpty ? "관련 도메인 상세" : officialIDs.joined(separator: ", "))", 10, color: muted),
        paragraph("전제  \(requirement.preconditions)", 10.5, color: muted),
        paragraph("동작  \(behavior)")
    ]
    for criterion in requirement.acceptance_criteria {
        lines.append(paragraph("\(criterion.id)  \(criterion.expected)", 10.8))
    }
    if let note = notes[requirement.id] {
        lines.append(paragraph("최신 범위·검증  \(note)", 10.7, color: accent, bold: true))
    }
    if !linked.use_cases.isEmpty || !linked.screens.isEmpty {
        lines.append(paragraph("유스케이스 \(linked.use_cases.joined(separator: ", "))  |  화면 \(linked.screens.joined(separator: ", "))", 9.8, color: muted))
    }
    if !implemented.isEmpty {
        lines.append(paragraph("Java 경로 후보  \(implemented.joined(separator: "  |  "))", 9.4, color: muted))
    }
    if !planned.isEmpty {
        lines.append(paragraph("기획 경로 중 Java 연결 미확인  \(planned.joined(separator: "  |  "))", 9.4, color: muted))
    }
    return Card(paragraphs: lines)
}
let categoryOrder = unique(requirements.map(\.category))
var pages: [DetailPage] = []
for category in categoryOrder {
    var current = DetailPage(category: category, cards: [])
    var used: CGFloat = 0
    for requirement in requirements.filter({ $0.category == category }).sorted(by: { $0.id < $1.id }) {
        let next = card(for: requirement)
        let measured = cardHeight(next)
        precondition(measured <= contentBottom - contentTop, "Requirement too tall: \(requirement.id) (\(measured))")
        if !current.cards.isEmpty && used + cardGap + measured > contentBottom - contentTop {
            pages.append(current)
            current = DetailPage(category: category, cards: [])
            used = 0
        }
        used += (current.cards.isEmpty ? 0 : cardGap) + measured
        current.cards.append(next)
    }
    if !current.cards.isEmpty { pages.append(current) }
}
let totalPages = pages.count + 2
let destination = URL(fileURLWithPath: args[4])
var media = CGRect(x: 0, y: 0, width: width, height: height)
guard let pdf = CGContext(destination as CFURL, mediaBox: &media, [kCGPDFContextTitle: "딸깍 최종 요구사항 정의서", kCGPDFContextAuthor: "4팀 신수빈·문하늘"] as CFDictionary) else { fatalError("Cannot create PDF") }
var pageNumber = 0
func rect(_ x: CGFloat, _ y: CGFloat, _ w: CGFloat, _ h: CGFloat, _ fill: CGColor) {
    pdf.setFillColor(fill)
    pdf.fill(CGRect(x: x, y: height - y - h, width: w, height: h))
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

@discardableResult
func draw(_ p: Paragraph, _ x: CGFloat, _ y: CGFloat, _ w: CGFloat) -> CGFloat {
    let text = attributed(p)
    let setter = CTFramesetterCreateWithAttributedString(text)
    let h = measure(p, w)
    let frame = CTFramesetterCreateFrame(setter, CFRangeMake(0, text.length), CGPath(rect: CGRect(x: x, y: height - y - h, width: w, height: h), transform: nil), nil)
    precondition(CTFrameGetVisibleStringRange(frame).length == text.length, "Clipped paragraph: \(p.text.prefix(60))")
    // Draw an invisible text layer, then the same shaped lines as vector paths.
    pdf.saveGState()
    pdf.setTextDrawingMode(.invisible)
    pdf.textMatrix = .identity
    CTFrameDraw(frame, pdf)
    pdf.restoreGState()
    let lines = CTFrameGetLines(frame) as! [CTLine]
    var origins = [CGPoint](repeating: .zero, count: lines.count)
    CTFrameGetLineOrigins(frame, CFRangeMake(0, 0), &origins)
    let frameOrigin = CTFrameGetPath(frame).boundingBox.origin
    for (line, origin) in zip(lines, origins) {
        let baseline = CGPoint(x: frameOrigin.x + origin.x, y: frameOrigin.y + origin.y)
        drawGlyphOutlines(line, at: baseline, color: p.color)
    }
    return h + p.gap
}
func begin(_ label: String, _ title: String, _ subtitle: String) {
    pageNumber += 1
    pdf.beginPDFPage(nil)
    rect(0, 0, width, height, white)
    rect(margin, 31, 4, 55, accent)
    draw(paragraph(label, 10, color: accent, bold: true), margin + 14, 30, innerWidth - 14)
    draw(paragraph(title, 23, bold: true), margin + 14, 43, innerWidth - 14)
    draw(paragraph(subtitle, 10, color: muted), margin + 14, 76, innerWidth - 14)
    rect(margin, 97, innerWidth, 0.7, border)
    rect(margin, 804, innerWidth, 0.7, border)
    draw(paragraph("딸깍  |  SSAFY 16기 광주 4반 4팀  |  2026.12.18", 9, color: muted), margin, 812, innerWidth - 65)
    draw(paragraph("\(pageNumber) / \(totalPages)", 9, color: muted), width - margin - 55, 812, 55)
}
func drawCard(_ card: Card, _ y: CGFloat) -> CGFloat {
    let measured = cardHeight(card)
    rect(margin, y, innerWidth, measured, soft)
    var top = y + cardInset
    for p in card.paragraphs { top += draw(p, margin + cardInset, top, cardWidth) }
    precondition(top <= y + measured)
    return y + measured + cardGap
}

begin("REQUIREMENTS", "딸깍 최종 요구사항 정의서", "공식 요구사항 및 최신 구현 추적 기준  |  하늘 077a5e9 / 수빈 71cc9a3")
let counts = [("\(requirements.filter { $0.type == "FUNCTIONAL" }.count)", "기능 요구사항"), ("\(requirements.filter { $0.type == "NON_FUNCTIONAL" }.count)", "비기능 요구사항"), ("\(requirements.filter { $0.type == "DATA" }.count)", "데이터 요구사항")]
for (i, item) in counts.enumerated() {
    let w = (innerWidth - 20) / 3
    let x = margin + CGFloat(i) * (w + 10)
    rect(x, 110, w, 70, soft)
    draw(paragraph(item.0, 25, color: accent, bold: true), x + 12, 118, w - 24)
    draw(paragraph(item.1, 11, bold: true), x + 12, 152, w - 24)
}
var top: CGFloat = 195
for p in [
    paragraph("\(requirements.count)개 요구사항 · \(criteria.count)개 인수 조건", 16, bold: true),
    paragraph("기획 v2 요구사항 명세와 v3 DB·API 추적표를 기준으로, 공식 필수 기능 10개 및 비기능 항목과 대응한다. Java 경로 후보는 추적표에서 확인된 Controller 연결이며 실행 합격 여부는 실제 검증 기록으로 판단한다."),
    paragraph("공동 작업 기준: Java·Vue·AI의 최종 통합판 전체 인수, 실제 사용자 편의와 성능 검증, 개인정보 보존 정책 및 일부 AI 정확성은 남아 있다. 문서는 최신 하늘 개발판과 수빈 브랜치 검증 범위를 기록한다."),
    paragraph("목차", 15, bold: true, gap: 8)
] { top += draw(p, margin, top, innerWidth) }
for category in categoryOrder {
    let firstPage = pages.firstIndex { $0.category == category }! + 3
    let count = requirements.filter { $0.category == category }.count
    top += draw(paragraph("\(category)   \(count)개 요구사항   ·   \(firstPage)쪽", 12, color: ink, gap: 5), margin + 8, top, innerWidth - 8)
}
for p in [
    paragraph("원본: planning-v2 요구사항명세서.json, specs/trace.json, specs/ssafy-compliance.json", 9.6, color: muted),
    paragraph("최신 범위: REQUIREMENTS.md, PROGRESS.md (2026-12-18). 기획 식별자 및 인수 조건 번호를 유지한다.", 9.6, color: muted)
] { top += draw(p, margin, top + 2, innerWidth) }
precondition(top < contentBottom)
pdf.endPDFPage()

begin("OFFICIAL REQUIREMENTS", "SSAFY 필수 기능 대조", "학교 공식 Java 자율 도메인 16-13 최종 명세 및 프로젝트 요구사항")
var y: CGFloat = contentTop
for feature in official.features {
    rect(margin, y, innerWidth, 39, soft)
    draw(paragraph("\(feature.id)   \(feature.title ?? "")", 12, bold: true), margin + 8, y + 3, innerWidth - 16)
    draw(paragraph("연결 요구사항  \(feature.requirements.joined(separator: ", "))", 10, color: muted), margin + 8, y + 20, innerWidth - 16)
    y += 44
}
y += 8
y += draw(paragraph("비기능 요구사항 대응", 14, bold: true), margin, y, innerWidth)
for row in official.nonfunctional {
    y += draw(paragraph("\(row.id)  ·  \(row.requirements.joined(separator: ", "))", 10.8, gap: 4), margin, y, innerWidth)
}
y += draw(paragraph("필수 기능은 개발 범위에서 구현되어 있으며, 공식 제출 PASS 판정은 최종 공동 통합판의 실행 증거와 정책 확인 후 결정한다.", 10.5, color: accent, bold: true), margin, y + 6, innerWidth)
precondition(y < contentBottom)
pdf.endPDFPage()

for detail in pages {
    begin("REQUIREMENT DETAIL", detail.category, "요구사항 · 사용자 인수 조건 · 현재 추적된 경로")
    var y = contentTop
    for item in detail.cards { y = drawCard(item, y) }
    precondition(y - cardGap <= contentBottom)
    pdf.endPDFPage()
}
precondition(pageNumber == totalPages)
pdf.closePDF()

guard let document = PDFDocument(url: destination), document.pageCount == totalPages else { fatalError("PDF page count mismatch") }
let extracted = (0..<document.pageCount).compactMap { document.page(at: $0)?.string }.joined(separator: "\n")
precondition(extracted.contains("딸깍 최종 요구사항 정의서") && ids.allSatisfy { extracted.contains($0) } && criteria.allSatisfy { extracted.contains($0.id) }, "PDF text coverage mismatch")
if args.count == 6 {
    let previews = URL(fileURLWithPath: args[5], isDirectory: true)
    try FileManager.default.createDirectory(at: previews, withIntermediateDirectories: true)
    for ix in 0..<document.pageCount {
        let image = document.page(at: ix)!.thumbnail(of: CGSize(width: 715, height: 1010), for: .mediaBox)
        guard let tiff = image.tiffRepresentation, let bitmap = NSBitmapImageRep(data: tiff), let png = bitmap.representation(using: .png, properties: [:]) else { fatalError("Cannot render PDF page") }
        try png.write(to: previews.appendingPathComponent(String(format: "page-%02d.png", ix + 1)))
    }
}
print("Generated \(document.pageCount) pages; verified \(requirements.count) requirements and \(criteria.count) acceptance criteria.")

import Foundation
import CoreGraphics
import CoreText
import PDFKit

// The source trace supplies the 35 use-case IDs and requirement titles.
struct TraceFile: Decodable { let requirements: [Trace] }
struct Trace: Decodable { let id: String; let title: String; let use_cases: [String] }
struct Case {
    let id: String
    let actors: [String]
    let detail: String
    let pending: Bool
    init(_ id: String, _ actors: [String], _ detail: String, pending: Bool = false) {
        self.id = id; self.actors = actors; self.detail = detail; self.pending = pending
    }
}
struct Group { let title: String; let cases: [Case]; let note: String }
let guest = "비회원", member = "회원", client = "의뢰인", developer = "개발자", admin = "관리자", ai = "AI 서비스"
let groups = [
    Group(title: "회원·개인 업무·공개 정보·운영", cases: [
        Case("UC-01", [guest, member], "일반 가입·로그인·로그아웃"),
        Case("UC-21", [member], "본인 프로젝트와 다음 행동 조회"),
        Case("UC-23", [member], "본인 정보·비밀번호·인증 수단 관리"),
        Case("UC-31", [member], "개인 보관·알림 읽음"),
        Case("UC-33", [guest, member], "공개가 허용된 과거 사업 참고 사례 조회"),
        Case("UC-32", [member, admin], "회원 신고 접수 / 관리자 처리·거래 제한·해제·이력")
    ], note: "일반 회원은 프로젝트별 의뢰인 또는 개발자로 참여한다. 관리자는 신고 처리·운영 조치를 수행하고 계약·검수의 당사자 권한은 갖지 않는다."),
    Group(title: "의뢰 초안·공고·개발자 프로필", cases: [
        Case("UC-02", [developer], "본인 프로필·경험 입력 및 공개 범위 설정"),
        Case("UC-03", [client], "의뢰 초안 작성·조건 저장"),
        Case("UC-04", [guest, client, developer], "의뢰인 게시 / 공개 공고 조회·검색"),
        Case("UC-05", [client], "본인 공고 수정·재모집·취소·조건부 삭제"),
        Case("UC-27", [client, ai], "동의한 초안 상담·직접 편집 / 모델 정확성 보완 필요")
    ], note: "공고는 의뢰인이 소유한다. 중요 조건 변경 시 이전 지원자는 재확인해야 하며 AI 상담 내용은 작성자가 확인·편집한다."),
    Group(title: "지원·선정·직접 초대", cases: [
        Case("UC-06", [client, developer], "개발자 지원·수정·철회 / 의뢰인 지원서 확인"),
        Case("UC-07", [client, developer], "의뢰인 선정 요청 / 개발자 수락 또는 거절"),
        Case("UC-24", [client, developer], "해당 공고의 의뢰인·지원자 질문과 답변"),
        Case("UC-25", [client, developer], "의뢰인 초대 발신 / 지정 개발자 수락·거절"),
        Case("UC-28", [client, developer, ai], "의뢰인 추천·지원 요청 / 개발자 응답·지원"),
        Case("UC-29", [client, ai], "공고 소유 의뢰인의 제출 제안 분석")
    ], note: "공개 지원·추천 후 지원 요청·직접 초대는 구분된다. 12월 18일 직접 초대 발신 범위를 의뢰인으로 확정했다. 분석·초대만으로 계약을 확정하지 않는다."),
    Group(title: "공동 작업·계약·변경 협의", cases: [
        Case("UC-08", [client, developer], "참여 프로젝트별 역할과 공동 작업 현황 조회"),
        Case("UC-09", [client, developer], "당사자가 작업 조건 전체안 작성·확인"),
        Case("UC-10", [client, developer], "제안과 상대의 동일 버전 동의"),
        Case("UC-11", [client, developer], "합의 버전·동의·과거 작업 이력 확인"),
        Case("UC-12", [client, developer], "추가 요청 등록·유형 결정"),
        Case("UC-13", [client, developer], "양측 수정안 제안과 같은 버전 동의"),
        Case("UC-22", [client, developer, ai], "의뢰인 AI 비교 요청 / 참여자 비교 확인·판단")
    ], note: "동시 변경·중복 처리와 이력 보존을 서버에서 검증한다. 의뢰인도 거절한 개발자 개정안의 수정안을 제안할 수 있다."),
    Group(title: "자료 공유·납품·재납품", cases: [
        Case("UC-14", [client, developer], "보완 진행 및 상대 확인"),
        Case("UC-15", [client, developer], "문서 소유자·허용된 참여자의 자료 공유·다운로드"),
        Case("UC-16", [client, developer], "개발자 납품·증빙 제출 / 의뢰인 확인"),
        Case("UC-17", [developer], "개발자가 검수 대상 결과물의 확인 요청"),
        Case("UC-26", [client, developer, ai], "허용 문서의 조건 추출 / 서비스 API·화면 연동 대기", pending: true)
    ], note: "자료 소유·공유 권한과 현재 확정 버전, 납품본을 검증한다. UC-26은 독립 프리뷰와 규격이 존재하며 공동 서비스 연결은 남아 있다."),
    Group(title: "검수·도움·지급·종료", cases: [
        Case("UC-18", [client, developer], "의뢰인 항목별 직접 검수·수정 요청 / 개발자 조회"),
        Case("UC-19", [client], "검수 결과 확인 후 의뢰인이 완료 결정"),
        Case("UC-20", [client, developer], "검수·정산 상태 확인 후 종료"),
        Case("UC-30", [client, developer, ai], "의뢰인 검수 안내 요청 / 참여자 안내 확인"),
        Case("UC-34", [client, developer], "확인 어려움·설명·증빙 보완·재검수"),
        Case("UC-35", [client, developer], "의뢰인 외부 지급 기록 / 개발자 수령 확인")
    ], note: "AI 안내는 절차와 예상 결과를 제공한다. 직접 검수 결과와 외부 지급·수령 확인을 분리하고 잔액과 미확인 지급이 있으면 완료를 제한한다.")
]
let args = CommandLine.arguments
precondition(args.count == 3 || args.count == 4, "Usage: swift export_submission_usecases_pdf.swift trace.json UseCase.pdf [preview-directory]")
let trace = try JSONDecoder().decode(TraceFile.self, from: Data(contentsOf: URL(fileURLWithPath: args[1])))
let source = Dictionary(uniqueKeysWithValues: trace.requirements.flatMap { row in row.use_cases.map { ($0, row) } })
let cases = groups.flatMap(\.cases)
precondition(cases.count == source.count && Set(cases.map(\.id)) == Set(source.keys), "Use-case coverage mismatch")
let width: CGFloat = 1190.55, height: CGFloat = 841.89, margin: CGFloat = 42
let ink = CGColor(red: 0.12, green: 0.17, blue: 0.23, alpha: 1)
let muted = CGColor(red: 0.35, green: 0.40, blue: 0.46, alpha: 1)
let border = CGColor(red: 0.79, green: 0.81, blue: 0.83, alpha: 1)
let soft = CGColor(red: 0.96, green: 0.96, blue: 0.97, alpha: 1)
let accent = CGColor(red: 0.89, green: 0.29, blue: 0.08, alpha: 1)
let white = CGColor(red: 1, green: 1, blue: 1, alpha: 1)
let palette: [String: CGColor] = [guest: muted, member: ink, client: accent, developer: CGColor(red: 0.15, green: 0.40, blue: 0.64, alpha: 1), admin: CGColor(red: 0.38, green: 0.26, blue: 0.56, alpha: 1), ai: CGColor(red: 0.16, green: 0.48, blue: 0.38, alpha: 1)]
let destination = URL(fileURLWithPath: args[2])
var media = CGRect(x: 0, y: 0, width: width, height: height)
guard let pdf = CGContext(destination as CFURL, mediaBox: &media, [kCGPDFContextTitle: "딸깍 최신 유스케이스 다이어그램", kCGPDFContextAuthor: "4팀 신수빈·문하늘"] as CFDictionary) else { fatalError("Cannot create PDF") }
var page = 0
func area(_ x: CGFloat, _ y: CGFloat, _ w: CGFloat, _ h: CGFloat) -> CGRect { CGRect(x: x, y: height - y - h, width: w, height: h) }
func rect(_ x: CGFloat, _ y: CGFloat, _ w: CGFloat, _ h: CGFloat, _ fill: CGColor, stroke: CGColor? = nil) {
    let box = area(x, y, w, h)
    pdf.setFillColor(fill); pdf.fill(box)
    if let stroke = stroke { pdf.setStrokeColor(stroke); pdf.setLineWidth(0.9); pdf.stroke(box) }
}
func line(_ x1: CGFloat, _ y1: CGFloat, _ x2: CGFloat, _ y2: CGFloat, _ color: CGColor, _ weight: CGFloat = 1.0) {
    pdf.setStrokeColor(color); pdf.setLineWidth(weight); pdf.move(to: CGPoint(x: x1, y: height - y1)); pdf.addLine(to: CGPoint(x: x2, y: height - y2)); pdf.strokePath()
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

func text(_ value: String, _ x: CGFloat, _ y: CGFloat, _ size: CGFloat = 14, _ color: CGColor = ink, bold: Bool = false, maxWidth: CGFloat = 0, center: Bool = false) {
    func make(_ fontSize: CGFloat) -> CTLine {
        let font = CTFontCreateWithName((bold ? "AppleSDGothicNeo-Bold" : "AppleSDGothicNeo-Regular") as CFString, fontSize, nil)
        return CTLineCreateWithAttributedString(NSAttributedString(string: value, attributes: [NSAttributedString.Key(kCTFontAttributeName as String): font, NSAttributedString.Key(kCTForegroundColorAttributeName as String): color]))
    }
    var fontSize = size, rendered = make(size)
    var measured = CGFloat(CTLineGetTypographicBounds(rendered, nil, nil, nil))
    if maxWidth > 0 && measured > maxWidth { fontSize *= maxWidth / measured; rendered = make(fontSize); measured = CGFloat(CTLineGetTypographicBounds(rendered, nil, nil, nil)) }
    let baseline = CGPoint(x: center ? x - measured / 2 : x, y: height - y - fontSize)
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
    line(margin, 109, width - margin, 109, border)
    line(margin, height - 39, width - margin, height - 39, border)
    text("딸깍  |  SSAFY 16기 광주 4반 4팀  |  2026.12.18", margin, height - 29, 10, muted)
    text("\(page) / \(groups.count + 1)", width - margin - 58, height - 29, 10, muted)
}
func actor(_ role: String, _ x: CGFloat, _ y: CGFloat) {
    let color = palette[role]!
    if role == ai {
        rect(x - 58, y - 28, 116, 54, white, stroke: color)
        text("«외부 서비스»", x, y - 20, 11, color, center: true)
        text(role, x, y - 3, 16, color, bold: true, center: true)
    } else {
        pdf.setStrokeColor(color); pdf.setLineWidth(2); pdf.strokeEllipse(in: area(x - 10, y - 31, 20, 20))
        line(x, y - 11, x, y + 13, color, 2)
        line(x - 18, y - 3, x + 18, y - 3, color, 2)
        line(x, y + 13, x - 15, y + 30, color, 2)
        line(x, y + 13, x + 15, y + 30, color, 2)
        text(role, x, y + 35, 15, color, bold: true, center: true)
    }
}

begin("USE-CASE DIAGRAM", "딸깍 최신 유스케이스 다이어그램", "35개 유스케이스 · 기획 식별자 및 프로젝트별 역할 권한 | 하늘 077a5e9 / 수빈 71cc9a3")
text("서비스 행위자", margin, 130, 18, ink, bold: true)
for (i, role) in [guest, member, client, developer, admin, ai].enumerated() { actor(role, margin + 88 + CGFloat(i) * 187, 220) }
text("일반 가입 계정은 프로젝트별로 의뢰인 또는 개발자 역할을 갖는다. 관리자와 AI는 당사자의 업무 확정 권한을 갖지 않는다.", margin, 300, 14, muted)
text("업무 영역", margin, 345, 18, ink, bold: true)
for (i, group) in groups.enumerated() {
    let x = margin + CGFloat(i % 2) * 562, y = 380 + CGFloat(i / 2) * 78
    rect(x, y, 538, 64, soft)
    text(String(format: "%02d", i + 1), x + 14, y + 10, 14, accent, bold: true)
    text(group.title, x + 47, y + 9, 18, ink, bold: true)
    text("\(group.cases.count)개 유스케이스 · \(i + 2)쪽", x + 47, y + 35, 13, muted)
}
text("표시: 실선은 행위자와 유스케이스의 관계이며, 주황색 점선은 서비스 연결이 남은 기능이다. 구체적인 실행 권한은 각 타원의 설명에 따른다.", margin, 712, 13, muted)
text("근거: specs/trace.json, 기획 요구사항 명세, REQUIREMENTS.md, PROGRESS.md. 공동 통합판의 최종 인수는 별도 검증으로 확정한다.", margin, 740, 12, muted)
pdf.endPDFPage()

for (i, group) in groups.enumerated() {
    begin("USE CASE \(String(format: "%02d", i + 1))", group.title, "딸깍 시스템 경계 · \(group.cases.count)개 유스케이스")
    let bx: CGFloat = 260, by: CGFloat = 139, bw: CGFloat = 670, bh: CGFloat = 589
    rect(bx, by, bw, bh, white, stroke: border)
    text("딸깍", bx + 15, by + 8, 12, muted, bold: true)
    let active = Set(group.cases.flatMap(\.actors))
    let left = [guest, member, client].filter { active.contains($0) }
    let right = [developer, admin, ai].filter { active.contains($0) }
    var positions: [String: CGPoint] = [:]
    for (roles, x) in [(left, CGFloat(120)), (right, CGFloat(1070))] {
        for (ix, role) in roles.enumerated() { positions[role] = CGPoint(x: x, y: by + bh * CGFloat(ix + 1) / CGFloat(roles.count + 1)) }
    }
    let center = width / 2
    let nodeWidth: CGFloat = 540, nodeHeight: CGFloat = 60
    let spacing = min(CGFloat(78), (bh - 52) / CGFloat(group.cases.count))
    let start = by + (bh - CGFloat(group.cases.count - 1) * spacing) / 2
    for (ix, usecase) in group.cases.enumerated() {
        let cy = start + CGFloat(ix) * spacing
        for role in usecase.actors {
            let p = positions[role]!
            let isLeft = p.x < center
            let endpoint = center + (isLeft ? -nodeWidth / 2 : nodeWidth / 2)
            line(p.x + (isLeft ? 23 : -23), p.y, endpoint, cy, palette[role]!, 1.0)
        }
    }
    for (role, p) in positions { actor(role, p.x, p.y) }
    for (ix, usecase) in group.cases.enumerated() {
        let cy = start + CGFloat(ix) * spacing
        let node = area(center - nodeWidth / 2, cy - nodeHeight / 2, nodeWidth, nodeHeight)
        pdf.setFillColor(soft); pdf.fillEllipse(in: node)
        pdf.setStrokeColor(usecase.pending ? accent : border); pdf.setLineWidth(1.1)
        if usecase.pending { pdf.setLineDash(phase: 0, lengths: [5, 4]) }
        pdf.strokeEllipse(in: node); pdf.setLineDash(phase: 0, lengths: [])
        let row = source[usecase.id]!
        text("\(usecase.id)  |  \(row.id)   \(row.title)", center, cy - 22, 16, ink, bold: true, maxWidth: nodeWidth - 55, center: true)
        text(usecase.detail, center, cy + 3, 12, usecase.pending ? accent : muted, maxWidth: nodeWidth - 55, center: true)
    }
    text(group.note, margin, 747, 13, muted, maxWidth: width - 2 * margin)
    pdf.endPDFPage()
}
pdf.closePDF()
guard let document = PDFDocument(url: destination), document.pageCount == groups.count + 1 else { fatalError("PDF page count mismatch") }
let extracted = (0..<document.pageCount).compactMap { document.page(at: $0)?.string }.joined(separator: "\n")
precondition(cases.allSatisfy { extracted.contains($0.id) }, "Missing use-case ID")
if args.count == 4 {
    let previews = URL(fileURLWithPath: args[3], isDirectory: true)
    try FileManager.default.createDirectory(at: previews, withIntermediateDirectories: true)
    for ix in 0..<document.pageCount {
        let image = document.page(at: ix)!.thumbnail(of: CGSize(width: 1191, height: 842), for: .mediaBox)
        guard let tiff = image.tiffRepresentation, let bitmap = NSBitmapImageRep(data: tiff), let png = bitmap.representation(using: .png, properties: [:]) else { fatalError("Cannot render PDF page") }
        try png.write(to: previews.appendingPathComponent(String(format: "page-%02d.png", ix + 1)))
    }
}
print("Generated \(document.pageCount) pages; verified \(cases.count) use cases.")

import Foundation
import CoreGraphics
import CoreText
import PDFKit

struct ScreenMap: Decodable { let as_of: String; let source_sha: String; let router: String; let screens: [Screen] }
struct Screen: Decodable {
    let id: String
    let title: String
    let route: String
    let components: [String]
    let access: String
    let actions: String
    let requirements: [String]
    let status: String
}
struct TraceFile: Decodable { let requirements: [Trace] }
struct Trace: Decodable { let id: String; let screens: [String] }
let args = CommandLine.arguments
precondition(args.count == 5 || args.count == 6, "Usage: swift export_submission_screen_map_pdf.swift screen-map.json trace.json team-directory ScreenMap.pdf [preview-directory]")
let mapping = try JSONDecoder().decode(ScreenMap.self,from:Data(contentsOf:URL(fileURLWithPath:args[1])))
let trace = try JSONDecoder().decode(TraceFile.self,from:Data(contentsOf:URL(fileURLWithPath:args[2])))
let teamDirectory = URL(fileURLWithPath:args[3],isDirectory:true)
let expected = Set(trace.requirements.flatMap(\.screens))
precondition(mapping.screens.count == expected.count && Set(mapping.screens.map(\.id)) == expected)
for screen in mapping.screens {
    precondition(Set(screen.requirements) == Set(trace.requirements.filter{$0.screens.contains(screen.id)}.map(\.id)))
    precondition(screen.components.allSatisfy { FileManager.default.fileExists(atPath:teamDirectory.appendingPathComponent($0).path) })
}
let width: CGFloat = 1190.55, height: CGFloat = 841.89, margin: CGFloat = 42
let ink = CGColor(red: 0.12, green: 0.17, blue: 0.23, alpha: 1)
let muted = CGColor(red: 0.35, green: 0.40, blue: 0.46, alpha: 1)
let border = CGColor(red: 0.81, green: 0.83, blue: 0.86, alpha: 1)
let soft = CGColor(red: 0.96, green: 0.96, blue: 0.97, alpha: 1)
let accent = CGColor(red: 0.89, green: 0.29, blue: 0.08, alpha: 1)
let white = CGColor(red: 1, green: 1, blue: 1, alpha: 1)
let green = CGColor(red: 0.12, green: 0.45, blue: 0.30, alpha: 1)
let blue = CGColor(red: 0.16, green: 0.40, blue: 0.65, alpha: 1)
let violet = CGColor(red: 0.43, green: 0.31, blue: 0.65, alpha: 1)

// Keep searchable text, but render glyph paths so the viewer needs no CJK font.
func glyphOutlines(_ line: CTLine, at baseline: CGPoint, color: CGColor, in pdf: CGContext) {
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
    pdf.saveGState(); pdf.setFillColor(color); pdf.addPath(outlines); pdf.fillPath(); pdf.restoreGState()
}
func frame(_ x: CGFloat, _ y: CGFloat, _ w: CGFloat, _ h: CGFloat) -> CGRect { CGRect(x: x, y: height - y - h, width: w, height: h) }
func rectangle(_ pdf: CGContext, _ x: CGFloat, _ y: CGFloat, _ w: CGFloat, _ h: CGFloat, _ fill: CGColor) { pdf.setFillColor(fill); pdf.fill(frame(x, y, w, h)) }
func rule(_ pdf: CGContext, _ x: CGFloat, _ y: CGFloat, _ endX: CGFloat, _ endY: CGFloat, _ color: CGColor = border, _ weight: CGFloat = 0.7) {
    pdf.setStrokeColor(color); pdf.setLineWidth(weight); pdf.move(to: CGPoint(x: x, y: height-y)); pdf.addLine(to: CGPoint(x: endX, y: height-endY)); pdf.strokePath()
}
func attributed(_ value: String, _ size: CGFloat, _ color: CGColor, bold: Bool) -> NSAttributedString {
    let font = CTFontCreateWithName((bold ? "AppleSDGothicNeo-Bold" : "AppleSDGothicNeo-Regular") as CFString, size, nil)
    return NSAttributedString(string: value, attributes: [NSAttributedString.Key(kCTFontAttributeName as String): font, NSAttributedString.Key(kCTForegroundColorAttributeName as String): color])
}
func text(_ pdf: CGContext, _ value: String, _ x: CGFloat, _ y: CGFloat, _ size: CGFloat, _ color: CGColor = ink, bold: Bool = false, maxWidth: CGFloat = 0, centered: Bool = false) {
    var fontSize = size; var line = CTLineCreateWithAttributedString(attributed(value, size, color, bold: bold))
    var measured = CGFloat(CTLineGetTypographicBounds(line, nil, nil, nil))
    if maxWidth > 0 && measured > maxWidth { fontSize *= maxWidth / measured; line = CTLineCreateWithAttributedString(attributed(value, fontSize, color, bold: bold)); measured = CGFloat(CTLineGetTypographicBounds(line, nil, nil, nil)) }
    let baseline = CGPoint(x: centered ? x-measured/2 : x, y: height-y-fontSize)
    pdf.saveGState(); pdf.setTextDrawingMode(.invisible); pdf.textMatrix = .identity; pdf.textPosition = baseline; CTLineDraw(line, pdf); pdf.restoreGState()
    glyphOutlines(line, at: baseline, color: color, in: pdf)
}
@discardableResult
func paragraph(_ pdf: CGContext, _ value: String, _ x: CGFloat, _ y: CGFloat, _ w: CGFloat, _ size: CGFloat, _ color: CGColor = ink, bold: Bool = false, limit: CGFloat) -> CGFloat {
    let source = attributed(value, size, color, bold: bold)
    let setter = CTFramesetterCreateWithAttributedString(source)
    let h = ceil(CTFramesetterSuggestFrameSizeWithConstraints(setter, CFRangeMake(0, source.length), nil, CGSize(width: w, height: 10000), nil).height) + 2
    precondition(h <= limit, "Text overflow: \(value)")
    let box = frame(x,y,w,h)
    let ctFrame = CTFramesetterCreateFrame(setter, CFRangeMake(0,source.length), CGPath(rect:box,transform:nil),nil)
    precondition(CTFrameGetVisibleStringRange(ctFrame).length == source.length, "Paragraph clipped")
    pdf.saveGState(); pdf.setTextDrawingMode(.invisible); pdf.textMatrix = .identity; CTFrameDraw(ctFrame,pdf); pdf.restoreGState()
    let lines = CTFrameGetLines(ctFrame) as! [CTLine]
    var origins = [CGPoint](repeating:.zero,count:lines.count)
    CTFrameGetLineOrigins(ctFrame,CFRangeMake(0,0),&origins)
    for (line,origin) in zip(lines,origins) { glyphOutlines(line,at:CGPoint(x:box.minX+origin.x,y:box.minY+origin.y),color:color,in:pdf) }
    return h
}
func createPDF(_ path: String, _ title: String) -> CGContext {
    var box = CGRect(x:0,y:0,width:width,height:height)
    guard let pdf = CGContext(URL(fileURLWithPath:path) as CFURL, mediaBox:&box, [kCGPDFContextTitle:title,kCGPDFContextAuthor:"4팀 신수빈·문하늘"] as CFDictionary) else { fatalError("Cannot create PDF") }
    return pdf
}
func header(_ pdf: CGContext, _ label: String, _ title: String, _ subtitle: String, _ page: Int, _ total: Int) {
    pdf.beginPDFPage(nil); rectangle(pdf,0,0,width,height,white)
    rectangle(pdf,margin,32,4,58,accent)
    text(pdf,label,margin+14,31,11,accent,bold:true)
    text(pdf,title,margin+14,47,25,ink,bold:true)
    text(pdf,subtitle,margin+14,82,12,muted)
    rule(pdf,margin,109,width-margin,109)
    rule(pdf,margin,height-39,width-margin,height-39)
    text(pdf,"딸깍  |  SSAFY 16기 광주 4반 4팀  |  기준일 \(mapping.as_of)",margin,height-29,10,muted)
    text(pdf,"\(page) / \(total)",width-margin-58,height-29,10,muted)
}

let rowsPerPage = 6
let detailPages = (mapping.screens.count + rowsPerPage - 1) / rowsPerPage
let total = detailPages + 1
let pdf = createPDF(args[4],"딸깍 화면 설계 추적표")
let subtitle = "기획 화면 ID · 실제 /team/ Router·컴포넌트·권한 대응 | 하늘 \(mapping.source_sha) 기준"
header(pdf,"SCREEN FLOW","딸깍 실제 화면 설계 및 이동 흐름",subtitle,1,total)
text(pdf,"화면 범위",margin,132,18,ink,bold:true)
let stats = [("\(mapping.screens.count)","기획 화면 ID"),("\(mapping.screens.filter{$0.status == "소스 대응 확인"}.count)","현재 소스 대응"),("\(mapping.screens.filter{$0.status == "연결 대기"}.count)","서비스 연결 대기")]
for (i,stat) in stats.enumerated() {
    let x = margin + CGFloat(i)*374
    rectangle(pdf,x,165,356,83,soft)
    text(pdf,stat.0,x+16,172,30,accent,bold:true)
    text(pdf,stat.1,x+16,214,14,ink,bold:true)
}
text(pdf,"의뢰인·개발자 핵심 이동 흐름",margin,275,18,ink,bold:true)
let flows: [(String,[(String,String)])] = [
    ("공고·선정",[("의뢰 초안","S-02-DRAFT"),("공고 등록","S-02-PUBLISH"),("지원 제출","S-04-APPLY"),("제안 비교","S-04-COMPARE"),("선정 수락","S-04-OFFER")]),
    ("계약·변경",[("최초 계약","S-06-AGREE"),("작업 공간","S-06-HOME"),("업무 요청","S-07-DETAIL"),("변경 합의","S-07-CHANGE"),("계약 이력","S-06-HISTORY")]),
    ("납품·종료",[("납품","S-08-DELIVERY"),("직접 검수","S-08-REVIEW"),("수정·재검수","S-08-HELP"),("정산 확인","S-09-SETTLEMENT"),("프로젝트 종료","S-09-CLOSE")])
]
for (i,flow) in flows.enumerated() {
    let y = CGFloat(310 + i*90)
    text(pdf,flow.0,margin,y+18,13,ink,bold:true)
    for (j,node) in flow.1.enumerated() {
        let x=margin+117+CGFloat(j)*198
        rectangle(pdf,x,y,173,57,soft)
        text(pdf,node.0,x+86.5,y+8,15,ink,bold:true,centered:true)
        text(pdf,node.1,x+86.5,y+32,10.5,muted,centered:true)
        if j<flow.1.count-1 { rule(pdf,x+174,y+28,x+194,y+28,accent,1.3); rule(pdf,x+194,y+28,x+188,y+24,accent,1.3); rule(pdf,x+194,y+28,x+188,y+32,accent,1.3) }
    }
}
text(pdf,"권한과 실제 진입 경로",margin,590,17,ink,bold:true)
paragraph(pdf,"공개 경로는 홈·공고 탐색·참고 사례이며 보호 경로는 로그인으로 연결된다. 관리자 화면은 활성 관리자에게만 허용된다. 계약·지원·자료는 서버에서 프로젝트별 접근 권한과 업무 상태를 확인한다.",margin,620,width-2*margin,13,muted,limit:43)
paragraph(pdf,"직접 초대와 추천 후 지원 요청도 계약 협의로 연결된다. S-06-EXTRACT는 FR-26 서비스 연결 대기로 표시했다. 화면 ID는 기존 설계를 유지하며 상세표의 대응은 소스 확인 범위다. 최종 공동 통합판의 실제 화면 및 사용성 검증은 공동 인수에서 확정한다.",margin,677,width-2*margin,13,muted,limit:56)
text(pdf,"근거: \(mapping.router), specs/trace.json, REQUIREMENTS.md 및 PROGRESS.md",margin,756,11,muted,maxWidth:width-2*margin)
pdf.endPDFPage()
for pageIndex in 0..<detailPages {
    header(pdf,"SCREEN INVENTORY","기획 화면과 실제 구현 대응",subtitle,pageIndex+2,total)
    let x=[margin,CGFloat(235),CGFloat(630),CGFloat(875)]
    rectangle(pdf,margin,126,width-2*margin,28,soft)
    for (i,label) in ["화면 ID / 요구사항","실제 경로·컴포넌트","화면에서 하는 일","조회·실행 권한"].enumerated() {text(pdf,label,x[i]+8,132,12,ink,bold:true)}
    for (index,row) in mapping.screens[(pageIndex*rowsPerPage)..<min((pageIndex+1)*rowsPerPage,mapping.screens.count)].enumerated() {
        let y=CGFloat(159+index*100)
        if index%2==0 {rectangle(pdf,margin,y,width-2*margin,98,soft)}
        text(pdf,row.id,x[0]+8,y+4,13,row.status=="연결 대기" ? accent:ink,bold:true)
        let titleH=paragraph(pdf,row.title,x[0]+8,y+22,x[1]-x[0]-16,12,ink,bold:true,limit:34)
        paragraph(pdf,row.requirements.joined(separator:", "),x[0]+8,y+25+titleH,x[1]-x[0]-16,9.5,muted,limit:23)
        let routeH=paragraph(pdf,row.route,x[1]+8,y+5,x[2]-x[1]-16,11.5,row.status=="연결 대기" ? accent:ink,bold:true,limit:43)
        paragraph(pdf,row.components.joined(separator:" · "),x[1]+8,y+8+routeH,x[2]-x[1]-16,10,muted,limit:40)
        paragraph(pdf,row.actions,x[2]+8,y+6,x[3]-x[2]-16,11.8,ink,limit:74)
        let accessH=paragraph(pdf,row.access,x[3]+8,y+6,width-margin-x[3]-16,11.8,ink,bold:true,limit:46)
        text(pdf,row.status,x[3]+8,y+10+accessH,11,row.status=="연결 대기" ? accent:green,bold:true)
        rule(pdf,margin,y+98,width-margin,y+98)
    }
    pdf.endPDFPage()
}
pdf.closePDF()
guard let doc=PDFDocument(url:URL(fileURLWithPath:args[4])),doc.pageCount==total else{fatalError("Page count mismatch")}
let textContent=(0..<doc.pageCount).compactMap{doc.page(at:$0)?.string}.joined(separator:"\n")
precondition(mapping.screens.allSatisfy{textContent.contains($0.id)})
if args.count == 6 {
    let dir=URL(fileURLWithPath:args[5],isDirectory:true)
    try FileManager.default.createDirectory(at:dir,withIntermediateDirectories:true)
    for i in 0..<doc.pageCount {
        let image=doc.page(at:i)!.thumbnail(of:CGSize(width:1191,height:842),for:.mediaBox)
        guard let tiff=image.tiffRepresentation,let bitmap=NSBitmapImageRep(data:tiff),let png=bitmap.representation(using:.png,properties:[:]) else{fatalError("Preview failure")}
        try png.write(to:dir.appendingPathComponent("page-\(i+1).png"))
    }
}
print("Verified \(mapping.screens.count) screen IDs, actual component files and linked requirements across \(doc.pageCount) pages")

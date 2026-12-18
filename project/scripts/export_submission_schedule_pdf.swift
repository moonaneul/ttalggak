import Foundation
import CoreGraphics
import CoreText
import PDFKit

struct Schedule: Decodable {
    let as_of: String
    let basis: String
    let presentation_goal: String
    let haneul_sha: String
    let subin_sha: String
    let develop_sha: String
    let tasks: [Task]
    let acceptance_remaining: [Acceptance]
}
struct Task: Decodable {
    let id: String
    let owner: String
    let title: String
    let start: Int?
    let end: Int?
    let depends: [String]
    let state: String
    let evidence: String
    let remaining: String
    var dates: String {
        guard let start, let end else { return "일정 미정" }
        return start == end ? "12/\(start)" : "12/\(start) ~ 12/\(end)"
    }
}
struct Acceptance: Decodable { let title: String; let task: String; let owner: String; let criteria: String }
let args = CommandLine.arguments
precondition(args.count == 4 || args.count == 5, "Usage: swift export_submission_schedule_pdf.swift schedule.json WBS.pdf Gantt.pdf [preview-directory]")
let schedule = try JSONDecoder().decode(Schedule.self, from: Data(contentsOf: URL(fileURLWithPath: args[1])))
let tasks = schedule.tasks
let ids = Set(tasks.map(\.id))
precondition(ids.count == tasks.count && tasks.allSatisfy { Set($0.depends).isSubset(of: ids) && !$0.depends.contains($0.id) })
precondition(tasks.allSatisfy { task in
    if let start = task.start, let end = task.end { return 1 <= start && start <= end && end <= 31 }
    return task.start == nil && task.end == nil
})
precondition(schedule.acceptance_remaining.allSatisfy { ids.contains($0.task) })
let dateParts = schedule.as_of.split(separator: "-")
let firstDay = tasks.compactMap(\.start).min()!, lastDay = tasks.compactMap(\.end).max()!
let asOfDay = Int(dateParts.last!)!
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
let ownerColors = ["하늘": blue, "수빈": violet, "공동": muted]
let stateColors = ["개발판 검증": green, "부분 확인": accent, "정리 중": blue, "확인 대기": muted, "예정": muted]
precondition(tasks.allSatisfy { ownerColors[$0.owner] != nil && stateColors[$0.state] != nil })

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
    text(pdf,"딸깍  |  SSAFY 16기 광주 4반 4팀  |  기준일 \(schedule.as_of)",margin,height-29,10,muted)
    text(pdf,"\(page) / \(total)",width-margin-58,height-29,10,muted)
}
let subtitle = "기존 12/24 발표 목표 · 12/18 확인 기록 반영 | 하늘 \(schedule.haneul_sha) · 수빈 \(schedule.subin_sha) · develop \(schedule.develop_sha)"
let rowsPerPage = 6
let wbsPages = (tasks.count + rowsPerPage - 1) / rowsPerPage
let wbs = createPDF(args[2],"딸깍 최종 WBS")
for pageIndex in 0..<wbsPages {
    header(wbs,"WORK BREAKDOWN STRUCTURE","딸깍 최종 WBS",subtitle,pageIndex+1,wbsPages)
    let x = [margin, CGFloat(144), CGFloat(432), CGFloat(562)]
    rectangle(wbs,margin,126,width-2*margin,28,soft)
    for (i,label) in ["작업 ID / 담당","작업·기존 목표·선행 작업","기준일 상태","확인된 결과 · 남은 인수"].enumerated() { text(wbs,label,x[i]+8,132,12,ink,bold:true) }
    for (index,task) in tasks[(pageIndex*rowsPerPage)..<min((pageIndex+1)*rowsPerPage,tasks.count)].enumerated() {
        let y: CGFloat = 158 + CGFloat(index)*82
        if index%2==0 { rectangle(wbs,margin,y,width-2*margin,80,soft) }
        text(wbs,task.id,x[0]+8,y+8,16,ink,bold:true)
        text(wbs,task.owner,x[0]+8,y+31,13,ownerColors[task.owner]!,bold:true)
        let titleH = paragraph(wbs,task.title,x[1]+8,y+6,x[2]-x[1]-16,14,ink,bold:true,limit:40)
        text(wbs,task.dates,x[1]+8,y+9+titleH,11,muted,bold:true)
        text(wbs,"선행: \(task.depends.isEmpty ? "없음" : task.depends.joined(separator:", "))",x[1]+8,y+25+titleH,10.5,muted,maxWidth:x[2]-x[1]-16)
        text(wbs,task.state,x[2]+8,y+10,13,stateColors[task.state]!,bold:true,maxWidth:x[3]-x[2]-16)
        let h = paragraph(wbs,task.evidence,x[3]+8,y+6,width-margin-x[3]-16,12.2,ink,limit:40)
        paragraph(wbs,"남음  \(task.remaining)",x[3]+8,y+10+h,width-margin-x[3]-16,11,muted,limit:30)
        rule(wbs,margin,y+80,width-margin,y+80)
    }
    if pageIndex == wbsPages-1 {
        text(wbs,"발표 전 공동 인수 순서",margin,660,15,ink,bold:true)
        for (index,item) in schedule.acceptance_remaining.enumerated() {
            let y=CGFloat(683+index*29)
            text(wbs,"\(item.task)  \(item.title)  |  \(item.owner)",margin,y,11.5,accent,bold:true,maxWidth:250)
            paragraph(wbs,item.criteria,margin+256,y,width-2*margin-256,11.5,ink,limit:26)
        }
    } else {
        text(wbs,"개발판 검증: 해당 기능의 실행 기록 확인. 부분 확인: 일부 시나리오 또는 문서 확인. 정리 중·확인 대기·예정: 최종 공동 인수 대기.",margin,695,12,muted,maxWidth:width-2*margin)
        text(wbs,"기존 목표 구간을 유지하며 실제 완료일이나 공식 최종 제출 마감은 확인된 기록에 한해 표시한다.",margin,720,12,muted)
    }
    wbs.endPDFPage()
}
wbs.closePDF()

let gantt = createPDF(args[3],"딸깍 최종 Gantt Chart")
header(gantt,"GANTT CHART","딸깍 최종 간트차트",subtitle,1,1)
let days = Array(firstDay...lastDay)
let startX: CGFloat=361, dayWidth: CGFloat=26, gridWidth=dayWidth*CGFloat(days.count), gridEnd=startX+gridWidth
let top: CGFloat=168, rowH: CGFloat=30.5
rectangle(gantt,margin,126,width-2*margin,34,soft)
text(gantt,"기존 WBS 작업",margin+8,134,13,ink,bold:true)
text(gantt,"12월 목표 구간",startX+gridWidth/2,115,11.2,muted,bold:true,centered:true)
for day in days { text(gantt,"\(day)",startX+CGFloat(day-firstDay)*dayWidth+dayWidth/2,134,12,day==asOfDay ? accent:ink,bold:day==asOfDay,centered:true) }
text(gantt,"12/18 실제 확인 상태",gridEnd+18,134,12,ink,bold:true)
for (index,task) in tasks.enumerated() {
    let y=top+CGFloat(index)*rowH
    if index%2==0 { rectangle(gantt,margin,y,width-2*margin,rowH,soft) }
    text(gantt,"\(task.id) · \(task.title)",margin+7,y+8,12,ink,bold:true,maxWidth:startX-margin-22)
    for i in 0...days.count { rule(gantt,startX+CGFloat(i)*dayWidth,y,startX+CGFloat(i)*dayWidth,y+rowH,border,0.45) }
    if let start=task.start, let end=task.end {
        let left=startX+CGFloat(start-firstDay)*dayWidth+3
        rectangle(gantt,left,y+7,CGFloat(end-start+1)*dayWidth-6,16,ownerColors[task.owner]!)
    } else { text(gantt,"기획 후속 일정 미정",startX+8,y+8,11,muted) }
    text(gantt,task.state,gridEnd+18,y+8,12,stateColors[task.state]!,bold:true)
    text(gantt,task.owner,gridEnd+138,y+8,11,ownerColors[task.owner]!)
}
let currentX=startX+(CGFloat(asOfDay-firstDay)+0.5)*dayWidth
rule(gantt,currentX,160,currentX,top+CGFloat(tasks.count)*rowH,accent,1.6)
let legendY: CGFloat=735
for (i,owner) in ["하늘","수빈","공동"].enumerated() {
    let x=margin+CGFloat(i)*108
    rectangle(gantt,x,legendY+2,18,12,ownerColors[owner]!)
    text(gantt,owner,x+24,legendY,12,ink)
}
rule(gantt,margin+332,legendY,margin+332,legendY+16,accent,1.6)
text(gantt,"기준일 12/18",margin+344,legendY,12,accent,bold:true)
text(gantt,"막대는 기존 계획 구간. 실제 확인 상태는 우측에 표시한다.",margin+476,legendY,12,muted)
text(gantt,"12/24는 기존 발표 목표이며, 공식 최종 제출 마감과 공동 통합판의 전체 인수 일자는 확인 대기 중이다.",margin,770,11,muted)
gantt.endPDFPage(); gantt.closePDF()

func validate(_ path: String, pages: Int, prefix: String) throws {
    guard let document = PDFDocument(url:URL(fileURLWithPath:path)), document.pageCount == pages else { fatalError("PDF page count mismatch") }
    let extracted=(0..<document.pageCount).compactMap{document.page(at:$0)?.string}.joined(separator:"\n")
    precondition(tasks.allSatisfy{extracted.contains($0.id)}, "Task text coverage mismatch")
    if args.count == 5 {
        let dir=URL(fileURLWithPath:args[4],isDirectory:true)
        try FileManager.default.createDirectory(at:dir,withIntermediateDirectories:true)
        for i in 0..<document.pageCount {
            let image=document.page(at:i)!.thumbnail(of:CGSize(width:1191,height:842),for:.mediaBox)
            guard let tiff=image.tiffRepresentation,let bitmap=NSBitmapImageRep(data:tiff),let png=bitmap.representation(using:.png,properties:[:]) else { fatalError("Preview failure") }
            try png.write(to:dir.appendingPathComponent("\(prefix)-\(i+1).png"))
        }
    }
    print("\(prefix): \(pages) pages, \(tasks.count) tasks verified")
}
try validate(args[2],pages:wbsPages,prefix:"WBS")
try validate(args[3],pages:1,prefix:"Gantt")

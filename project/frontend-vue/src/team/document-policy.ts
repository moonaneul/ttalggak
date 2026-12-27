export const minBytes = 8
export const maxBytes = 10 * 1024 * 1024
const invalidType = '확장자와 파일 내용을 확인해 주세요. PDF 또는 UTF-8 TXT만 첨부할 수 있어요.'

export async function fileProblem(file: File): Promise<string> {
  if (file.size < minBytes || file.size > maxBytes) return '8바이트 이상 10MB 이하인 파일을 선택해 주세요.'
  const name = file.name.trim()
  if (name !== file.name || name.length > 200 || /[\/\\\p{Cc}\p{Cf}]/u.test(name)) return '파일 이름을 확인해 주세요.'
  const ext = /^.+\.(pdf|txt)$/i.exec(name)?.[1].toLowerCase()
  if (!ext) return invalidType
  const mime = file.type.split(';')[0].trim().toLowerCase()
  if (mime && mime !== 'application/octet-stream' && mime !== (ext === 'pdf' ? 'application/pdf' : 'text/plain')) return invalidType
  if (ext === 'pdf') {
    const head = await file.slice(0, 12).text()
    const tail = await file.slice(-2048).text()
    return /^%PDF-(?:1\.[0-7]|2\.0)[\r\n]/.test(head) && /startxref\s+\d{1,10}\s+%%EOF\s*$/.test(tail) ? '' : invalidType
  }
  const bytes = await file.arrayBuffer()
  let text: string
  try { text = new TextDecoder('utf-8', { fatal:true }).decode(bytes) }
  catch { return invalidType }
  if (!text.trim() || text.startsWith('%PDF-') || /[\u0000-\u0008\u000B\u000C\u000E-\u001F\u007F-\u009F]/.test(text)) return invalidType
  return ''
}

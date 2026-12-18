import type { IntakeDraft, RequestItem } from './intake-api'

export type Suggestion = Pick<RequestItem, 'title' | 'text' | 'kind' | 'state'> & {
  item_id: string; item_key: string; source_ids: string[]
}
export type SourceLines = { label: string; text: string; original?: string }[]

export function commercialTerm(key: string | null) {
  return key === 'budget' || key === 'delivery_date'
}

export function requirementLabel(key: string | null, kind: RequestItem['kind']) {
  if (key === 'budget') return '희망 예산'
  if (key === 'delivery_date') return '희망 개발 기간'
  return kind === 'CONDITION' ? '의뢰 조건' : '요청 기능'
}

// Old runs can still contain a verbatim reply. A clearer label alone would
// not fix it: Java applies the original server-side suggestion by ID.
const assent = /^(?:네+|예+|응|넵|아니요|아니오|아뇨|그래요|맞아요|맞습니다|좋아요|그렇습니다|(?:네+|예+|응|넵)?(?:그(?:랬|렇게(?:했|됐|되었))으면좋겠(?:어요|습니다)|그렇게(?:되면좋겠어요|해주세요)))$/
const price = /^(?:비용|견적|가격|개발비|예산)?[이가은는]?얼마(?:나|정도)?(?:들|드|나오|일|인|예|죠|할|되|쯤|$)/
const period = /^(?:(?:최대|약|대략)?(?:\d+|한|두|세|네|일|이|삼|사)(?:개월|달|주일|주|일)(?:이?내|안|정도)?(?:에|로)?(?:되었으면좋겠어요|됐으면좋겠어요|이면좋겠어요|해주세요|요)?|다음달까지|일정협의가능)$/
const internal = /(?:\b[a-f\d]{8}(?:-[a-f\d]{4}){3}-[a-f\d]{12}\b|\b[a-f\d]{64}\b|\bdraft-\d+-(?:title|brief|deadline|budget|item)|\bq-(?:budget|delivery_date|scope_[\da-f]+|primary_action)\b|\b(?:FEATURE|CONDITION|UNDECIDED|KNOWN|EXCLUDED)\b)/i

// Earlier consultation runs can end inside a model-generated example.
// Only repair an unambiguous prefix. Keep the original source and question ID.
const indirect: Record<string, string> = {
  '시는지': '시나요', '하는지': '하나요', '되는지': '되나요', '있는지': '있나요',
  '없는지': '없나요', '한지': '한가요', '된지': '됐나요', '인지': '인가요',
}
// A trailing question mark can be generated after an unfinished example.
// Match nested delimiters in the text we will actually show to the user.
function balanced(text: string) {
  const pair: Record<string, string> = { '(': ')', '（': '）', '[': ']', '{': '}', '‘': '’', '“': '”', '「': '」', '『': '』' }
  const stack: string[] = []
  for (const char of text.replace(/(?<=[a-zA-Z])['’](?=[a-zA-Z])/gu, '')) {
    if (char === stack.at(-1)) stack.pop()
    else if (char === '"' || char === "'") stack.push(char)
    else if (pair[char]) stack.push(pair[char])
    else if (')）]}’”」』'.includes(char)) return false
  }
  return stack.length === 0
}

const dangling = /(?:거나|또는|그리고|혹은|예를\s*들(?:어|면)|(?:이|[’'"»”」』)])나|[,，:：]|…|\.{2,})\s*[?？]$/u
export function presentQuestion(value: string) {
  if (internal.test(value)) return { label: '이 질문의 원문을 확인할 수 없어요. 다시 상담해 주세요.', canAnswer: false }
  const text = value.trim()
  const completePairs = balanced(text)
  // Some existing requests are complete sentences even without a question mark.
  if (completePairs && /(?:주세요|주십시오|부탁드립니다|부탁드려요|바랍니다|알려줘요)[.。!?？]?$/u.test(text))
    return { label: /[.。!?？]$/u.test(text) ? text : text + '.', canAnswer: true }
  if (text.length > 2 && /[?？]$/u.test(text) && completePairs && !dangling.test(text)
      && !/(?:예를\s*들(?:어|면)|가령|예시)[^?？]*나[?？]$/u.test(text))
    return { label: text, canAnswer: true }
  const stem = text.split(/(?:[,，:：]\s*|\s+|\s*[(（]\s*)(?:예를\s*들(?:어|면)|가령|예(?:시)?\s*[:：])/u, 1)[0]
    .trim().replace(/[,，.。?？]+$/u, '').trim()
  if (stem.length >= 3 && balanced(stem) && !/[?？\n]/u.test(stem)) {
    if (/(?:주세요|주십시오|부탁드립니다|부탁드려요|바랍니다)$/u.test(stem))
      return { label: stem + '.', canAnswer: true }
    if (/(?:나요|까요|가요|세요|죠|지요|어요|아요|해요|예요|이에요|니까)$/u.test(stem)) {
      return { label: stem + '?', canAnswer: true }
    }
    if (/어떤|어느|어떻게|언제|몇|무엇|누가|누구|어디/u.test(stem)) {
      for (const [suffix, ending] of Object.entries(indirect)) {
        if (stem.endsWith(suffix)) return { label: stem.slice(0, -suffix.length) + ending + '?', canAnswer: true }
      }
    }
  }
  return { label: '이전 질문이 중간에 끊겼어요. 다시 상담해 주세요.', canAnswer: false }
}

export function questionReason(value: string) {
  const reason = value.trim()
  if (internal.test(reason) || !balanced(reason) || dangling.test(reason) || reason === '현재 의뢰에서 함께 정할 내용입니다.') return ''
  if (reason.endsWith('’') && reason.includes('‘') && reason.includes('정해지지 않았어요.')) return reason
  return /(?:다|요|죠|니다|[.。!?？])$/u.test(reason) && !/(?:…|\.{2,})$/u.test(reason) ? reason : ''
}

function unsupportedReply(value: string) {
  const raw = value.replace(/[\s,.!?~。！？]+/gu, '')
  if (assent.test(raw))
    return '답변이 가리키는 내용을 확인해 주세요'
  if (price.test(raw))
    return '예상 비용 문의'
  if (period.test(raw))
    return '기간에 대한 답변'
  if (internal.test(value)) return '항목 내용을 확인할 수 없어요'
}

export function presentSuggestion(item: Suggestion, sources: Map<string, SourceLines>) {
  const missing = !item.source_ids?.length || item.source_ids.some(id => !sources.has(id))
  const normalize = (text: string) => text.normalize('NFC').replace(/[\s.!?。！？]+/gu, '')
  const bodyKey = normalize(item.text)
  const copied = bodyKey && bodyKey === normalize(item.title)
    && item.source_ids?.some(id => sources.get(id)?.some(line => normalize(line.text) === bodyKey))
  const legacy = (copied ? '원문을 그대로 옮긴 항목이에요. 구현할 내용을 다시 정리해 주세요.' : '') || unsupportedReply(item.text) ||
    (item.title.trim() !== '좋아요' || !item.text.trim() ? unsupportedReply(item.title) : undefined)
  const term = commercialTerm(item.item_key)
  const condition = item.kind === 'CONDITION' || term
  const title = legacy || item.title.trim()
  const body = item.text.trim()
  const text = legacy || title === body ? '' : body
  const selectable = !legacy && !missing && item.state !== 'EXCLUDED'
  return { item, title, text, legacy, condition, term, missing, selectable }
}

// Match the draft snapshot used by Java's ConsultationInputBuilder. Never
// infer the source from the display order or from a non-unique short answer.
export async function consultationSources(draft: IntakeDraft) {
  const sources = new Map<string, SourceLines>()
  const prefix = 'draft-' + draft.draftId + '-'
  sources.set(prefix + 'title', [{ label: '의뢰 제목', text: draft.title }])
  sources.set(prefix + 'brief', [{ label: '의뢰 원문', text: draft.brief }])
  sources.set(prefix + 'budget', [{ label: '저장한 예산', text: draft.budgetMode === 'AMOUNT' && draft.budgetAmountWon != null
    ? draft.budgetAmountWon.toLocaleString('ko-KR') + '원' : '협의' }])
  sources.set(prefix + 'deadline', [{ label: '저장한 희망 완료일', text: draft.desiredCompletionDate || '협의' }])
  for (const item of draft.items) {
    if (item.itemId) sources.set(prefix + 'item-' + item.itemId, [{ label: item.title, text: item.text }])
  }
  if (globalThis.crypto?.subtle) {
    const seen = new Set<string>()
    await Promise.all((draft.consultationAnswers ?? []).map(async a => {
      if (!a.aiRunId || !a.questionId || !a.answerText?.trim() || !a.questionText?.trim() || internal.test(a.questionText)) return
      const bytes = new TextEncoder().encode(a.aiRunId + ':' + a.questionId)
      const digest = await crypto.subtle.digest('SHA-256', bytes).catch(() => null)
      if (!digest) return
      const hex = Array.from(new Uint8Array(digest), b => b.toString(16).padStart(2, '0')).join('')
      const source = 'answer-' + hex
      if (seen.has(source)) { sources.delete(source); return }
      seen.add(source)
      const display = presentQuestion(a.questionText)
      sources.set(source, [
        { label: '상담 질문', text: display.label, original: display.label !== a.questionText ? a.questionText : undefined },
        { label: '내 답변', text: a.answerText },
      ])
    }))
  }
  return sources
}

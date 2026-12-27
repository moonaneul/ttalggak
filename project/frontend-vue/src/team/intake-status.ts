import type { IntakeDraft, RequestItem } from './intake-api'

export type Suggestion = Pick<RequestItem,'title'|'text'|'kind'|'state'> & {
  item_id: string; item_key?: string; source_ids?: string[]
}
export type AppliedDraft = {
  draft: IntakeDraft
  appliedItems: { sourceItemId: string; draftItemId: string }[]
}

export function recruitmentStatus(items: RequestItem[]) {
  const incomplete = items.findIndex(i => !i.title.trim() || (i.state === 'KNOWN' && !i.text.trim()))
  const features = items.filter(i => i.kind === 'FEATURE' && i.state !== 'EXCLUDED')
  const direct = items.length > 0 && incomplete < 0
  return { incomplete, direct, canPublish: direct && features.length > 0, features: features.length }
}

// Same identifier as ConsultationInputBuilder. Never infer attribution from similar words.
export async function answerSource(run: string, question: string) {
  const bytes = new TextEncoder().encode(run + ':' + question)
  const hash = await crypto.subtle.digest('SHA-256', bytes)
  return 'answer-' + Array.from(new Uint8Array(hash), b => b.toString(16).padStart(2,'0')).join('')
}

export function receiptFor(saved: AppliedDraft, suggestions: Suggestion[]) {
  return saved.appliedItems.flatMap(link => {
    const proposal = suggestions.find(s => s.item_id === link.sourceItemId)
    const index = saved.draft.items.findIndex(item => item.itemId === link.draftItemId)
    if (!proposal || index < 0) return []
    return [{ index, refs: proposal.source_ids?.filter(s => s.startsWith('answer-')) ?? [] }]
  })
}
export type Receipt = ReturnType<typeof receiptFor>

// Legacy servers have no provenance field. Their tab cache is scoped to the exact draft hash.
export function storeReceipt(saved: AppliedDraft, suggestions: Suggestion[]) {
  if (saved.draft.appliedSources) return readReceipt(saved.draft)
  const rows = receiptFor(saved, suggestions)
  try {
    sessionStorage.setItem('intake-apply-' + saved.draft.draftId,
      JSON.stringify({ scope: saved.draft.scopeHash, rows }))
  } catch { /* Private browsing can disable tab storage. */ }
  return rows
}
export function readReceipt(draft: IntakeDraft): Receipt {
  if (draft.appliedSources) {
    return draft.appliedSources.flatMap(row => {
      const index = draft.items.findIndex(item => item.itemId === row.draftItemId)
      if (index < 0 || row.draftVersion > draft.rowVersion) return []
      return [{ index, refs: row.answerRefs }]
    })
  }
  try {
    const entry = JSON.parse(sessionStorage.getItem('intake-apply-' + draft.draftId) || 'null')
    if (entry?.scope === draft.scopeHash && Array.isArray(entry.rows) &&
      entry.rows.every((r: Receipt[number]) => Number.isInteger(r.index) && draft.items[r.index] && Array.isArray(r.refs))) {
      return entry.rows
    }
  } catch { /* Do not claim a previous application without a matching receipt. */ }
  return []
}

export function proposalDiff(draft: IntakeDraft, item: Suggestion, audience: RequestItem['audience']) {
  const old = draft.items.find(row => row.itemId === item.item_id)
  if (!old) return null
  const state = { KNOWN: '포함', UNDECIDED: '미정', EXCLUDED: '제외' }
  const who = { OWNER: '운영자', CUSTOMER: '고객', COMMON: '공통' }
  const kind = { FEATURE: '기능', CONDITION: '조건' }
  return [
    ['이름', old.title, item.title], ['내용', old.text, item.text],
    ['종류', kind[old.kind], kind[item.kind]], ['범위', state[old.state], state[item.state]],
    ['이용 대상', who[old.audience], who[audience]],
  ].filter(([, before, after]) => before !== after)
}

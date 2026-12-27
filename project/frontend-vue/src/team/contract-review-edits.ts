import { termInputs } from './contract-format'
import type { ClauseTask, ContractPreviewView, Guard, Citation } from './contract-intelligence-view'

export type ReviewTopic = 'PAYMENT' | ClauseTask
export type TermKey = typeof termInputs[number]['key']
export type Edit = { field: TermKey | ''; addition: string; selected: boolean }
export type Finding = {
  topic: ReviewTopic | 'GAP_PRIVACY' | 'GAP_COST' | 'GAP_MIGRATION' | 'GAP_OPERATIONS'; context?: string; label: string; question: string; edit?: Edit
  priority: boolean; original?: string; reason?: string
  cite?: {law:Citation;text:string;label?:string}
  cross?: {law:Citation;text:string}|null
}
export type Terms = Record<TermKey, string>
export type ReviewChange = { guard: Guard; base: EditBase; changes: Partial<Terms> }
const isField = (s: unknown): s is TermKey => termInputs.some(t => t.key === s)

export function readEdit(raw: unknown, topic: ReviewTopic): Edit | undefined {
  const option = (raw as { editSuggestion?: Record<string, unknown> })?.editSuggestion
  if (!option || option.topic !== topic || !(option.field === '' || isField(option.field)) ||
    typeof option.addition !== 'string' || !option.addition.trim() || option.addition.length > 2000) return
  return { field:option.field, addition:option.addition, selected:false }
}

// Capture only fields already checked by readContractPreview. Retain every
// original input needed by the existing all-fields supplement endpoint.
type Facts = {
  savedTerms: Terms
  schedule: {taxType:string; startMode:string; startDate:string|null; reviewStartRule:string;
    explicitReviewDate:string|null; reviewDays:number; recheckDays:number}
  criteria: {required:boolean; requirementId:string; inspectorType:string; method:string; expectedResult:string; environmentJson:string}[]
}
export function editBase(raw: unknown, view:ContractPreviewView) {
  if (!view.payment || !view.inspection) return
  const facts = (raw as {preview:{facts:Facts}}).preview.facts
  const s = facts.schedule
  if (!['INCLUDED','EXCLUDED','EXEMPT'].includes(s.taxType) ||
    !termInputs.every(t => typeof facts.savedTerms[t.key] === 'string' && facts.savedTerms[t.key].trim())) return
  // The existing save command always writes required checks and only a single note.
  // Keep richer or optional checks read-only rather than losing fields on save.
  const criteria = []
  for (const c of facts.criteria) {
    if (c.required !== true) return
    let env
    try { env = JSON.parse(c.environmentJson) } catch { return }
    if (!env || Object.keys(env).length!==1 || typeof env.note!=='string' || !env.note.trim()) return
    criteria.push({
      requirementId:c.requirementId, inspectorType:c.inspectorType, method:c.method,
      expectedResult:c.expectedResult, environmentNote:env.note as string,
    })
  }
  if (!criteria.length) return
  const original = Object.fromEntries(termInputs.map(t=>[t.key,facts.savedTerms[t.key]])) as Terms
  return {original,criteria, terms:{...original, taxType:s.taxType, startMode:s.startMode, startDate:s.startDate ?? '',
    reviewStartRule:s.reviewStartRule, explicitReviewDate:s.explicitReviewDate ?? '', reviewDays:s.reviewDays,
    recheckDays:s.recheckDays, paymentDueDate:view.payment.dueDate ?? ''}}
}
export type EditBase = NonNullable<ReturnType<typeof editBase>>

export function combine(original:Terms, options: Edit[]) {
  const changes: Partial<Terms> = {}
  for (const {field,addition,selected} of options) {
    if (!selected) continue
    if (!isField(field)) return { changes, error:'수정할 조건을 선택해 주세요.' }
    const sentence = addition.trim()
    if (!sentence || sentence.includes('[일수]')) return { changes, error:'선택한 문구의 빈칸을 채워 주세요.' }
    const prior = changes[field] ?? original[field]
    if (prior.includes(sentence)) return { changes, error:'이미 포함된 문구가 있어요.' }
    const after = prior + '\n' + sentence
    if (after.length > 2000) return { changes, error:'기존 내용과 합쳐 2,000자 이내로 줄여 주세요.' }
    changes[field] = after
  }
  return { changes, error:'' }
}

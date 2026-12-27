import type { Application, ApplicationDraft, Posting, Thread } from './recruitment'

// The included option is an explicit commitment to the posted item, never the default.
// INCLUDED requires non-empty text in Java. Store the selected option verbatim.
export const scopeChoice = '공고 조건 그대로 포함'
const legacyChoice = '공고에 적힌 범위대로 구현합니다.'
export function scopeOnly(answer?: {state: string; text?: string | null}) {
  return answer?.state === 'INCLUDED' && [scopeChoice, legacyChoice].includes(answer.text?.trim() ?? '')
}
// Keep historical analysis and user-entered details intact. Only remove the
// legacy automatic quote when the original included answer is the preset.
export function comparisonReason(text: string, answer?: Application['answers'][number]) {
  if (!scopeOnly(answer)) return text
  const quote = '제안서 원문 «' + answer!.text.trim() + '»'
  return text.replace(quote, '').trim()
}
export const noExtraCosts = '추가 비용 없음'

export function applicationTerms(budget: number | null, previous?: Application): ApplicationDraft {
  if (previous && ['SUBMITTED', 'RECONFIRM'].includes(previous.status)) {
    return {
      quoteAmountWon: previous.quoteAmountWon, durationDays: previous.durationDays,
      availableStartDate: previous.availableStartDate ?? '', workPlan: previous.workPlan, additionalCosts: previous.additionalCosts,
    }
  }
  return { quoteAmountWon: budget, durationDays: null, availableStartDate: '', workPlan: '', additionalCosts: '' }
}

// The delivery deadline is the start date plus durationDays, in calendar days.
export function daysToTarget(start: string, target: string | null) {
  if (!start || !target) return null
  const days = (Date.parse(target) - Date.parse(start)) / 86400000
  return Number.isInteger(days) && days > 0 ? days : null
}

export function pendingScope(items: Posting['items'], answers: Application['answers'], threads: Thread[]) {
  return items.flatMap(item => {
    const state = answers.find(a => a.itemId === item.itemId)?.state
    if (item.state === 'EXCLUDED' || state === 'EXCLUDED' || (item.state === 'KNOWN' && state === 'INCLUDED')) return []
    const current = threads.filter(t => t.basisCurrent && t.itemId === item.itemId)
    if (current.some(t => t.status === 'ANSWERED' && t.latestReply)) return []
    return [{ itemId: item.itemId, title: item.title, waiting: current.some(t => t.status === 'OPEN') }]
  })
}

export function scheduleSummary(start: string, duration: number | null, target: string | null) {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(start) || !duration || !Number.isInteger(duration) || duration < 1) return null
  const begin = Date.parse(start + 'T00:00:00Z')
  if (!Number.isFinite(begin) || new Date(begin).toISOString().slice(0, 10) !== start) return null
  const finish = begin + duration * 86400000
  if (!Number.isFinite(finish) || finish > Date.parse('9999-12-31')) return null
  const completionDate = new Date(finish).toISOString().slice(0, 10)
  const slackDays = target ? Math.round((Date.parse(target + 'T00:00:00Z') - finish) / 86400000) : null
  return { completionDate, slackDays, overdue: slackDays !== null && slackDays < 0 }
}
export function daysUntil(target: string | null, now = new Date()) {
  if (!target || !/^\d{4}-\d{2}-\d{2}$/.test(target)) return null
  const today = Date.UTC(now.getFullYear(), now.getMonth(), now.getDate())
  const day = Date.parse(target + 'T00:00:00Z')
  if (!Number.isFinite(day) || new Date(day).toISOString().slice(0, 10) !== target) return null
  return Math.round((day - today) / 86400000)
}

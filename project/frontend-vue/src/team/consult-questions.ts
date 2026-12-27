import type { DraftInput } from './intake-api'

type DraftChoices = Pick<DraftInput, 'brief' | 'budgetMode' | 'deadlineMode' | 'budgetAmountWon' | 'desiredCompletionDate'> & {
  consultationAnswers?: readonly { questionId?: string; questionText: string; answerText: string }[]
}
type Question = { question_id: string; question: string; reason: string }

// Compare objectives only for the small set of prompts with a single clear intent.
// A shared q-detail ID can also mean two different things.
function purpose(text: string) {
  const key = text.normalize('NFC').replace(/[\s?？.]/g, '')
  if (/^(어떤기능을어떻게사용하고싶으세요|누가어떤작업을하고,그결과로무엇을확인해야하나요|어떤기능이필요한가요)$/.test(key)) return 'primary-action'
  if (/^(?:희망|개발|제작)?예산(?:이정해졌나요|은얼마인가요|을정하셨나요)/.test(key)) return 'budget'
  if (/^(?:희망완료일이정해졌나요|희망납기는언제인가요|언제까지개발을마치면될까요)/.test(key)) return 'deadline'
  return key
}

// Existing runs are immutable. Keep their IDs for answer submission and preserve
// conflict prompts, which share the same IDs as the old default questions.
export function visibleQuestions(draft: DraftChoices, questions: Question[]) {
  const budget = draft.budgetMode === 'NEGOTIABLE' || (draft.budgetMode === 'AMOUNT' && draft.budgetAmountWon != null)
  const due = draft.deadlineMode === 'NEGOTIABLE' || (draft.deadlineMode === 'DATE' && !!draft.desiredCompletionDate)
  const answered = (draft.consultationAnswers ?? []).filter(a => a.answerText.trim())
  const seen = new Set<string>()
  return questions.filter(q => {
    const key = purpose(q.question)
    const conflict = /서로 달|서로 다른|모순|상충|충돌|이전 값|정정|어느 값|바꿀|다른 값/.test(q.question + ' ' + q.reason)
    if (conflict) return true
    if ((budget && key === 'budget') || (due && key === 'deadline')) return false
    if (answered.some(a => purpose(a.questionText) === key)) return false
    if (key === 'primary-action' && answered.some(a => a.questionId === q.question_id)) return false
    if (seen.has(key)) return false
    seen.add(key)
    return true
  }).map(q => {
    const legacy = q.question_id === 'q-detail' && /^‘([^’]*?(예약|접수|신청))[^’]*’에 필요한 정보는 무엇인가요\?$/.exec(q.question)
    if (!legacy) return q
    const [, title, action] = legacy
    const task = /^(?:[가-힣A-Za-z0-9]{1,10} ){0,2}(예약|접수|신청)$/.test(title) && draft.brief.includes(title) ? title : action
    const method = /QR|큐알/i.test(draft.brief) ? 'QR 코드로 ' : ''
    const question = /수기|종이|손으로\s*(?:쓰|적)/.test(draft.brief)
      ? '지금 종이에 적는 항목 중 ' + method + action + '할 때도 꼭 남겨야 하는 건 무엇인가요?'
      : task + '할 때 어떤 항목을 기록하면 될까요?'
    return { ...q, question, reason: '실제 개인정보는 적지 말고, ‘접수 시간’처럼 항목 이름만 알려 주세요.' }
  })
}

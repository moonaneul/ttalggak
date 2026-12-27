import assert from 'node:assert/strict'
import { test } from 'node:test'
import { visibleQuestions } from '../src/team/consult-questions.ts'

const draft = {
  brief: '수기 접수를 큐알코드로 바꿔 주세요.',
  budgetMode: 'NEGOTIABLE', budgetAmountWon: null, deadlineMode: 'NEGOTIABLE', desiredCompletionDate: null
} as const
test('answered objectives stay closed across alternate wording and IDs', () => {
  const saved = { ...draft, consultationAnswers: [
    { questionId: 'q-detail', questionText: '어떤 항목이 필요한가요?', answerText: '아직 미정이에요.' },
  ] }
  const prompts = [
    { question_id: 'q-detail', question: '어떤 기능을 어떻게 사용하고 싶으세요?', reason: '' },
    { question_id: 'q-other', question: '어떤 항목이 필요한가요？', reason: '' },
    { question_id: 'q-view', question: '조회 권한은 누구에게 줄까요?', reason: '' },
    { question_id: 'q-view2', question: '조회 권한은 누구에게 줄까요?', reason: '' },
  ]
  assert.deepEqual(visibleQuestions(saved, prompts), [prompts[2]])
})

const old = [
  {question_id: 'q-detail', question: '‘큐알코드 접수 시 전산화’에 필요한 정보는 무엇인가요?', reason: ''},
  {question_id: 'q-budget', question: '개발 예산이 정해졌나요, 협의 예정인가요?', reason: ''},
  {question_id: 'q-delivery_date', question: '희망 완료일이 정해졌나요, 협의 예정인가요?', reason: ''}
]

test('old saved runs keep the question ID but ask for familiar field names only', () => {
  const snapshot = structuredClone(old)
  const shown = visibleQuestions(draft, old)
  assert.deepEqual(shown.map(q => q.question_id), ['q-detail'])
  assert.match(shown[0].question, /종이.*QR 코드로 접수/)
  assert.doesNotMatch(shown[0].question, /전산화/)
  assert.match(shown[0].reason, /개인정보/)
  assert.deepEqual(old, snapshot)
})
test('concrete choices and conflict resolution are independent', () => {
  const conflict = { ...old[1], question: '‘예산’ 값이 서로 달라요. 250만원 / 300만원 중 어느 값을 반영할까요?' }
  const scope = { ...old[0], question: '예약 마감 시간은 언제인가요?' }
  const fixed = { ...draft, budgetMode: 'AMOUNT', budgetAmountWon: 2500000, deadlineMode: 'DATE', desiredCompletionDate: '2027-04-30' } as const
  assert.deepEqual(visibleQuestions(fixed, [old[1],old[2]]), [])
  assert.deepEqual(visibleQuestions(fixed, [scope,conflict]), [scope,conflict])
})

test('alternate commercial retries stay hidden without hiding customer fees, deadlines or corrections', () => {
  const retry = [
    { ...old[1], question: '희망 예산은 얼마인가요? 아직 정하지 않았다면 견적을 요청하시겠어요?' },
    { ...old[2], question: '언제까지 개발을 마치면 될까요? 일정은 협의할 수 있나요?' },
  ]
  const scope = [
    { ...old[0], question: '회원이 낼 이용료는 얼마인가요?' },
    { ...old[0], question: '반납 기한은 언제인가요?' },
    { ...old[2], question: '희망 완료일이 서로 달라요. 어느 날짜가 맞나요?' },
  ]
  for (const d of [draft, { ...draft, budgetMode:'AMOUNT', budgetAmountWon:750000, deadlineMode:'DATE', desiredCompletionDate:'2027-03-01' } as const]) {
    assert.deepEqual(visibleQuestions(d, [...retry, ...scope]), scope)
  }
})

import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
import ts from 'typescript'
async function load(name) {
  const source = await readFile(new URL('../src/team/' + name + '.ts', import.meta.url), 'utf8')
  const js = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.ESNext } }).outputText
  return import('data:text/javascript;base64,' + Buffer.from(js).toString('base64'))
}
const { scheduleSummary, daysUntil } = await load('application-review')
assert.deepEqual(scheduleSummary('2028-02-28', 2, '2028-03-02'), { completionDate: '2028-03-01', slackDays: 1, overdue: false })
assert.deepEqual(scheduleSummary('2027-12-30', 3, '2028-01-01'), { completionDate: '2028-01-02', slackDays: -1, overdue: true })
assert.deepEqual(scheduleSummary('2027-02-10', 5, '2027-02-15'), { completionDate: '2027-02-15', slackDays: 0, overdue: false })
assert.equal(scheduleSummary('', 3, '2027-02-15'), null)
assert.equal(scheduleSummary('2027-02-30', 3, '2027-03-15'), null)
assert.equal(scheduleSummary('2027-02-10', 0, null), null)
assert.equal(daysUntil('2027-01-01', new Date(2026, 11, 31, 23, 59)), 1)
assert.equal(daysUntil('2027-02-30'), null)
const { skillSearchTerm } = await load('skill-search')
assert.equal(skillSearchTerm('자바'), 'Java')
assert.equal(skillSearchTerm(' 자바 스크립트 '), 'JavaScript')
assert.equal(skillSearchTerm('스프링 부트'), 'Spring Boot')
assert.equal(skillSearchTerm(' GraphQL '), 'GraphQL')
const { visibleQuestions } = await load('consult-questions')
const answered = { brief: '', budgetMode: 'NEGOTIABLE', deadlineMode: 'NEGOTIABLE', consultationAnswers: [{ questionText: '취소 기준은 무엇인가요?', answerText: '방문 하루 전까지입니다.' }] }
const repeated = { question_id: 'q-cancel', question: '취소 기준은 무엇인가요?', reason: '규칙 확인' }
assert.deepEqual(visibleQuestions(answered, [repeated]), [])
assert.equal(visibleQuestions(answered, [{ ...repeated, reason: '답변과 본문의 기준이 서로 다른 상태로 충돌합니다.' }]).length, 1)
assert.equal(visibleQuestions(answered, [{ ...repeated, question: '운영자가 취소할 때는 어떻게 하나요?' }]).length, 1)
console.log('PASS calendar arithmetic, deadline boundaries, skill aliases, repeated questions and conflict preservation')

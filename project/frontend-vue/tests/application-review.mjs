import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
import ts from 'typescript'

const source = await readFile(new URL('../src/team/application-review.ts', import.meta.url), 'utf8')
const js = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2022 } }).outputText
const { comparisonReason, scopeChoice, scopeOnly, applicationTerms, daysToTarget, pendingScope } =
  await import('data:text/javascript;base64,' + Buffer.from(js).toString('base64'))

for (const text of [scopeChoice, '공고에 적힌 범위대로 구현합니다.']) {
  const reason = '설명 문장\n제안서 원문 «' + text + '»'
  assert.equal(comparisonReason(reason, {state:'INCLUDED', text}), '설명 문장')
  assert.equal(comparisonReason(reason, {state:'DISCUSS', text}), reason)
  assert.equal(scopeOnly({state: 'INCLUDED', text}), true)
  assert.equal(scopeOnly({state: 'DISCUSS', text}), false)
  assert.equal(scopeOnly({state: 'INCLUDED', text: text + ' 단, 환불은 별도입니다.'}), false)
}
assert.equal(applicationTerms(300000).quoteAmountWon, 300000)
assert.equal(applicationTerms(null).quoteAmountWon, null)
const saved = { quoteAmountWon: 420000, durationDays: 30, availableStartDate: '2027-02-28', workPlan: '원문', additionalCosts: '없음' }
for (const status of ['SUBMITTED', 'RECONFIRM']) {
  assert.deepEqual(applicationTerms(300000, { ...saved, status }), saved)
}
assert.equal(daysToTarget('2027-03-01', '2027-03-28'), 27)
assert.equal(daysToTarget('2028-02-28', '2028-03-01'), 2)
for (const start of ['', '2027-03-28', '2027-04-01']) assert.equal(daysToTarget(start, '2027-03-28'), null)
assert.equal(daysToTarget('2027-03-01', null), null)

const items = ['KNOWN','UNDECIDED','KNOWN','EXCLUDED','UNDECIDED','KNOWN'].map((state,i) => ({ itemId: String(i), title: '항목'+i, state }))
const answers = ['INCLUDED','INCLUDED','DISCUSS','DISCUSS','EXCLUDED','UNANSWERED'].map((state,i) => ({ itemId: String(i), state }))
const thread = { itemId: '1', basisCurrent: true, status: 'ANSWERED', latestReply: { answer: '회신' } }
const blocked = threads => pendingScope(items,answers,threads).map(row => [row.itemId, row.waiting])
const before = [['1',false],['2',false],['5',false]]
assert.deepEqual(blocked([]), before)
assert.deepEqual(blocked([{ ...thread, basisCurrent: false }, { ...thread, status: 'CANCELED' }, { ...thread, latestReply: null }]), before)
assert.deepEqual(blocked([{ ...thread, status: 'OPEN', latestReply: null }]), [['1',true],['2',false],['5',false]])
assert.deepEqual(blocked([thread]), before.slice(1))
assert.deepEqual(blocked(['1','2','5'].map(itemId => ({ ...thread, itemId }))), [])
console.log('PASS application budget, revisions, calendar duration, pending items, current replies, stale and canceled threads')

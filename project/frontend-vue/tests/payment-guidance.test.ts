import assert from 'node:assert/strict'
import { test } from 'node:test'
import { paymentWindow, paymentPrompt } from '../src/team/payment-guidance.ts'

test('one relative deadline stays grounded in the saved clause', () => {
  for (const term of ['최종 검수를 승인한 날부터 3영업일 이내', '납품 후 10일 안에', '청구일로부터 2주 이내']) {
    assert.equal(paymentWindow('대금은 '+term+' 지급합니다.'),term)
    assert.match(paymentPrompt(term,'기한을 넘기면 언제 지급하나요?'), /새 지급일/)
    assert.match(paymentPrompt(term,'지급 기한은 어떻게 계산하나요?'), /첫날/)
    assert.equal(paymentPrompt(term,'입금 지연 시 이자는 언제 지급하나요?'),'')
  }
})
test('preserve specific questions and ambiguous schedules', () => {
  for (const text of ['납품 후 5일 이내 또는 승인 후 2일 안에', '단계별 납품 후 10일 안에', '입금일 협의']) {
    assert.equal(paymentWindow(text),'')
    assert.equal(paymentPrompt(paymentWindow(text),'입금이 늦으면 어떻게 하나요?'),'')
  }
})

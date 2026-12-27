// Only summarize a single relative payment deadline. Keep the original clause and review accessible.
export function paymentWindow(clause: string): string {
  const amounts = clause.match(/\d+\s*(?:영업일|일|주|개월)\s*(?:이내|안에)/g)
  if (amounts?.length !== 1 || /(?:중도금|분할|차수별|단계별|각각|또는|예외|단,)/.test(clause)) return ''
  const match = clause.match(/(?:최종\s*)?(?:검수|인수|납품|승인|계약|청구|정산)(?:을|를)?(?:\s*(?:완료|합격|승인|확정|체결))?(?:한\s*날|일)?\s*(?:후|로?부터)\s*\d+\s*(?:영업일|일|주|개월)\s*(?:이내|안에)/)
  return match?.[0] ?? ''
}

export function paymentPrompt(window: string, question: string | null): string {
  if (!window || !question || !/지급|입금|송금/.test(question)
      || /이자|위약|배상|분할|중도금|선금|수수료|세금|세액|증빙|해지|취소|환불|계좌|공제/.test(question)) return ''
  if (/지연|늦|지나|넘기|넘어|미지급/.test(question))
    return '기한 안에 지급하기 어렵다면 언제, 어떻게 개발자에게 알리고 새 지급일을 정할까요?'
  if (/언제|기한|기일|지급일/.test(question) && /첫날|휴일|계산|영업일|기산/.test(question))
    return '기한을 계산할 때 첫날을 포함하나요? 휴일은 어떻게 계산하나요?'
  return ''
}

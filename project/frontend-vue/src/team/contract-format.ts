export const termInputs = [
  { key: 'paymentClause', label: '지급 조건' }, { key: 'additionalCosts', label: '추가 비용 기준' },
  { key: 'sourceCodeClause', label: '소스코드와 자료 인도 조건' }, { key: 'defectSupportClause', label: '오류 대응 조건' },
  { key: 'cancellationClause', label: '중도 종료 조건' },
] as const
export const labels: Record<string, string> = {
  DRAFT: '제출 전', PENDING: '상대 확인 대기', APPROVED: '양측 확인 완료', REJECTED: '거절됨',
  WITHDRAWN: '철회됨', STALE: '다시 작성 필요', INCLUDED: '포함', EXCLUDED: '제외', DEFERRED: '미정',
  INCLUDED_TAX: '부가세 포함', EXCLUDED_TAX: '부가세 별도', EXEMPT: '면세',
  AGREED_START: '협의한 날부터', FIXED_DATE: '지정 착수일', SUBMISSION: '납품 제출일',
  ACCESS_CONFIRMED: '접근 확인일', EXPLICIT_DATE: '지정 검수 시작일', CLIENT: '의뢰인', DEVELOPER: '개발자', EXTERNAL_REPORT: '외부 보고서',
  SUBMIT: '제출 확인', ACCEPT: '수락', REJECT: '거절', WITHDRAW: '철회',
}
export const won = (value: number) => new Intl.NumberFormat('ko-KR').format(value) + '원'
export function environmentNote(source: string) {
  try { return String(JSON.parse(source).note ?? '') }
  catch { return source }
}

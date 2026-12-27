export const termInputs = [
  { key: 'paymentClause', label: '지급 조건', hint: '지급 시점과 방법, 선금이나 잔금이 있다면 각각의 조건' },
  { key: 'additionalCosts', label: '추가 비용 기준', hint: '호스팅·도메인·유료 서비스 비용 부담과 추가 작업 승인 절차' },
  { key: 'sourceCodeClause', label: '소스코드와 자료 인도 조건', hint: '인도할 파일과 운영 자료, 저작권 귀속·이용 범위, 제3자 라이선스' },
  { key: 'defectSupportClause', label: '오류 대응 조건', hint: '하자 보완 범위, 지원 기간과 연락 방법' },
  { key: 'cancellationClause', label: '중도 종료 조건', hint: '종료 통보 방식, 완료분 정산과 자료 인도·반환 기준' },
] as const
export const labels: Record<string, string> = {
  DRAFT: '제출 전', PENDING: '상대 확인 대기', APPROVED: '양측 확인 완료', REJECTED: '거절됨',
  WITHDRAWN: '철회됨', STALE: '다시 작성 필요', INCLUDED: '포함', EXCLUDED: '제외', DEFERRED: '미정',
  INCLUDED_TAX: '부가세 포함', EXCLUDED_TAX: '부가세 별도', EXEMPT: '면세',
  AGREED_START: '협의한 날부터', FIXED_DATE: '지정 착수일', SUBMISSION: '납품 제출일',
  ACCESS_CONFIRMED: '납품 자료 열람 확인일', EXPLICIT_DATE: '지정 검수 시작일', CLIENT: '의뢰인', DEVELOPER: '개발자', EXTERNAL_REPORT: '외부 보고서',
  SUBMIT: '제출 확인', ACCEPT: '수락', REJECT: '거절', WITHDRAW: '철회',
}
export const won = (value: number) => new Intl.NumberFormat('ko-KR').format(value) + '원'
export const signedWon = (value: number) => value === 0 ? '변동 없음' : `${value > 0 ? '+' : '−'}${won(Math.abs(value))}`
export const signedDays = (value: number) => value === 0 ? '기간 변동 없음' : `${value > 0 ? '+' : '−'}${Math.abs(value)}일`
export const inspectionStatusLabels: Record<string, string> = {
  OPEN: '검수 중', CHANGES_REQUESTED: '수정 요청됨', ACCEPTED: '검수 합격', STALE: '이전 검수',
}
export const developerCheckLabels = { PASS: '정상', FAIL: '문제 발견', NOT_RUN: '미실행' }
export function environmentNote(source: string) {
  try { return String(JSON.parse(source).note ?? '') }
  catch { return source }
}

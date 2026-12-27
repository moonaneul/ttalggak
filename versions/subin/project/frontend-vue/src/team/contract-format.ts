export const termInputs = [
  { key: 'paymentClause', label: '지급 조건', hint: '언제, 어떻게 지급할지 적어 주세요. 선금과 잔금은 각각의 지급 조건을 적어 주세요.' },
  { key: 'additionalCosts', label: '추가 비용 기준', hint: '호스팅과 도메인 등 별도 비용을 누가 부담하고 추가 작업은 어떻게 승인할지 적어 주세요.' },
  { key: 'sourceCodeClause', label: '소스코드와 자료 인도 조건', hint: '넘겨줄 파일과 운영 자료, 저작권자, 이용 범위와 외부 자료의 사용 조건을 적어 주세요.' },
  { key: 'defectSupportClause', label: '오류 대응 조건', hint: '어떤 오류를 언제까지 고쳐 줄지, 어디로 연락하면 되는지 적어 주세요.' },
  { key: 'cancellationClause', label: '중도 종료 조건', hint: '중도 종료를 알리는 방법과 완료한 작업의 정산 기준, 자료를 넘기거나 돌려주는 방법을 적어 주세요.' },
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
export const inspectionStatusLabels: Record<string, string> = {
  OPEN: '검수 중', CHANGES_REQUESTED: '수정 요청됨', ACCEPTED: '검수 합격', STALE: '이전 검수',
}
export const developerCheckLabels = { PASS: '정상', FAIL: '문제 발견', NOT_RUN: '미실행' }
export function environmentNote(source: string) {
  try { return String(JSON.parse(source).note ?? '') }
  catch { return source }
}

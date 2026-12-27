/** Strip fixture annotations only when presenting labels; source data stays intact. */
export function displayText<T>(value: T): T | string {
  if (typeof value !== 'string') return value
  return value
    .replace(/\[시연 [a-f0-9]{6}\]\s*/gi, '')
    .replace(/\[실행 검증\]\s*/g, '')
    .replace(/\[합성 시연\s*·\s*([^\]]+)\]\s*/g, '$1 · ')
    .replace(/합성 시연용\s*/g, '')
    .replace(/합성 시연\s*/g, '')
    .replace(/합성 (?=예약 계정|운영 메모|검수 기준|납품 메모|납품본|검수 링크|지급 기록)/g, '')
    .replace(/\bdemo-[a-f0-9]{6}-[a-z0-9-]+\b/gi, '납품 확인 자료')
}

export function displayName<T>(value: T): T | string {
  const label = displayText(value)
  return typeof label === 'string'
    ? label.replace(/(개발자|운영자|열람 검증 계정)\s+[a-f0-9]{6}$/i, '$1')
        .replace(/^열람 검증 계정$/, '열람 계정')
    : label
}

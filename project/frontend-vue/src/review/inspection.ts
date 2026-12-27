import { confirmedChange } from '../studio-content'

interface Scope { features: string[]; terms: string; reminder?: string }
export interface Criterion { id: string; title: string; basis: string; prepare: string; action: string; expected: string; route: string }

export function contractCriteria(contract: Scope | undefined): Criterion[] {
  if (!contract) return []
  const items: Criterion[] = []
  if (contract.features.includes('메뉴 소개')) items.push({
    id: 'menu', title: '메뉴 소개', basis: '기능 범위 · 메뉴 소개', prepare: '납품 샘플의 손님 화면',
    action: '저녁 메뉴에서 식당이 소개하는 메뉴를 엽니다.', expected: '손님 화면에서 메뉴를 확인할 수 있습니다.', route: '',
  })
  if (contract.features.includes('온라인 예약')) items.push({
    id: 'booking', title: '온라인 예약', basis: '기능 범위 · 온라인 예약', prepare: '손님 화면과 점주 화면',
    action: '예약을 신청하고, 점주가 처리한 뒤 손님 화면에서 정보와 결과를 봅니다.', expected: '신청한 예약 정보와 점주가 처리한 상태가 표시됩니다.', route: '&section=booking',
  }, {
    id: 'cancel', title: '직접 취소 기한', basis: '추가 합의 조건 · 취소와 전화 안내', prepare: '기한에 맞춘 확정 예약과 기한이 지난 확정 예약',
    action: '두 경우에서 손님 화면의 취소 버튼을 눌러 반응을 비교합니다.', expected: contract.terms, route: '&section=booking',
  })
  if (contract.features.includes('점주용 관리')) items.push({
    id: 'management', title: '점주용 예약 관리', basis: '기능 범위 · 점주용 관리', prepare: '점주 화면에 표시되는 승인 대기 예약',
    action: '서로 다른 예약을 승인하고 거절해 목록에서 상태를 확인합니다.', expected: '목록에 예약 정보와 선택한 상태가 표시됩니다.', route: '&view=desk',
  })
  if (contract.reminder) {
    const standard = contract.reminder === confirmedChange
    items.push({
      id: 'time', title: '전날 발송 날짜·시각', basis: '추가 합의 · 방문 전날과 발송 시각', prepare: '점주 화면의 시연 기준 시각',
      action: standard ? '전날 17:59, 18:00과 다른 날 18:00을 각각 실행해 발송 기록을 봅니다.' : '합의된 날짜와 시각에 대한 확인 자료를 확인합니다.',
      expected: standard ? '방문 전날 18:00에만 발송 조건이 맞습니다.' : contract.reminder, route: '&view=desk',
    }, {
      id: 'notification', title: '방문 전날 문자 대상', basis: '추가 합의 · 발송 대상·반복·취소 제외', prepare: '점주 화면의 확정 R-101과 취소 R-102',
      action: standard ? '전날 18:00 발송을 실행하고 두 예약의 결과와 반복 실행 건수를 봅니다.' : '합의된 대상과 반복 발송 조건에 대한 확인 자료를 확인합니다.',
      expected: contract.reminder, route: '&view=desk',
    })
  }
  return items
}

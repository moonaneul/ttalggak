export const people = {
  booking: {
    name: '예약메이커',
    tech: 'Vue · Spring · MySQL',
    example: '카페 예약·메뉴 관리 웹사이트',
    evidence: '손님이 메뉴를 보고 예약하고, 점주가 예약을 승인하거나 메뉴를 수정하는 화면을 만들었습니다.',
    fit: '이번 의뢰의 손님용 예약과 사장님용 승인 화면에 비슷한 작업 경험이 있습니다.',
    price: 300,
    days: 21,
    support: 14,
  },
  web: {
    name: '웹공방',
    tech: 'React · Node.js · PostgreSQL',
    example: '매장 고객·문자 인증 관리 웹사이트',
    evidence: '휴대폰 문자 인증과 고객 정보, 매장 관리 화면을 담당했습니다.',
    fit: '휴대폰 인증과 관리자 화면에 관련 경험이 있습니다. 메뉴와 좌석 예약 범위는 제안에서 확인해야 합니다.',
    price: 380,
    days: 28,
    support: 30,
  },
}

export type PersonId = keyof typeof people
export const requestText = '전화 예약을 놓치는 일이 많아요. 손님이 메뉴를 보고 예약하면 사장님이 예약을 승인할 수 있었으면 해요.'
export const reminderText = '방문 전날, 확정된 예약의 손님에게 안내 문자를 자동으로 보내 주세요.'
export const baseScope = '메뉴 소개 · 예약 신청 · 사장님 승인 · 예약 결과 문자'
export const confirmedChange = '예약 전날 오후 6시 확정 예약자에게 한 번만 발송하고, 취소된 예약은 제외합니다.'
export const formatMoney = (amount: number) => new Intl.NumberFormat('ko-KR').format(amount) + '만 원'

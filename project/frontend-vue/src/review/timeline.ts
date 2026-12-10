const startValue = Date.UTC(2026, 11, 4)
const dayLength = 86400000
const format = new Intl.DateTimeFormat('ko-KR', { month: 'short', day: 'numeric', timeZone: 'UTC' })

export const demoDate = (offset: number) => format.format(new Date(startValue + offset * dayLength))
export const demoStart = demoDate(0)

export const scheduleFeatures = [
  { feature: '메뉴 소개', title: '레스토랑 메뉴 소개 화면', detail: '손님이 메뉴와 가격을 확인하는 공개 화면을 만들어요.' },
  { feature: '온라인 예약', title: '온라인 예약 기능', detail: '손님이 날짜와 인원을 정해 예약을 신청하고 결과를 확인해요.' },
  { feature: '점주용 관리', title: '점주용 예약 관리', detail: '점주가 들어온 예약을 확인하고 승인하거나 거절해요.' },
  { feature: '문자 안내', title: '예약 결과 문자 기능', detail: '예약 승인·거절 결과를 손님에게 문자로 알리는 동작을 연결해요.' },
]

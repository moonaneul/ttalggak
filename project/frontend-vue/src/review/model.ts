import { reactive } from 'vue'
import { briefKey } from '../review-handoff'
import { people, requestText, type PersonId } from '../studio-content'

export const availableFeatures = ['메뉴 소개', '온라인 예약', '점주용 관리', '문자 안내']

interface Message { from: 'assistant' | 'owner'; message: string }
export const review = reactive({
  messages: [{ from: 'assistant', message: '안녕하세요! 어떤 일을 웹사이트로 해결하고 싶으세요? 매장을 어떻게 운영하는지 편하게 적어주세요.' }] as Message[],
  brief: { title: '', reason: '', features: [] as string[] },
  cancelPolicy: '',
  invitation: {} as Partial<Record<PersonId, number>>,
  changeText: '방문 전날, 확정된 예약의 손님에게 안내 문자를 자동으로 보내 주세요.',
  checkedChange: '',
  changeKind: '' as '' | 'additional' | 'clarify' | 'covered',
  discussionReady: false,
})

export function sendConsultation(input: string) {
  const text = input.trim()
  if (!text) return
  const menu = /메뉴|소개/.test(text)
  const excludesBooking = /예약[은는이도]?\s*(필요\s*없|없어|빼|제외)|메뉴( 소개)?만/.test(text)
  const booking = /예약/.test(text) && !excludesBooking
  const example = /식당|레스토랑|가게|매장/.test(text)
  const nextFeatures = new Set(review.brief.features)
  if (menu) nextFeatures.add('메뉴 소개')
  if (booking) {
    nextFeatures.add('온라인 예약')
    nextFeatures.add('점주용 관리')
  }
  if (/문자|알림/.test(text)) nextFeatures.add('문자 안내')
  if (excludesBooking) {
    nextFeatures.delete('온라인 예약')
    nextFeatures.delete('점주용 관리')
    review.cancelPolicy = ''
  }
  review.messages.push({ from: 'owner', message: text })
  review.brief.features = [...nextFeatures]
  if (!review.brief.title || text === requestText) {
    review.brief.title = (example ? '레스토랑 ' : '') + (menu && booking ? '메뉴·예약 웹사이트' : booking ? '예약 웹사이트' : menu ? '메뉴 소개 웹사이트' : '외주 의뢰')
  }
  review.brief.reason = [review.brief.reason, text].filter(Boolean).join('\n')
  const included = review.brief.features.join(', ')
  review.messages.push({
    from: 'assistant',
    message: included
      ? booking
        ? `${included}를 초안에 넣었어요. 손님이 예약한 뒤 가게에서 직접 승인하는 흐름으로 정리했습니다. 방문 몇 시간 전까지 취소할 수 있으면 될까요?`
        : `${included}를 초안에 넣었어요. 실제 공고에 올리기 전에 제목과 포함할 기능을 확인해 주세요.`
      : '어떤 화면이나 기능이 필요한지 한 가지 예를 들어 주시면 공고 내용을 더 구체적으로 정리할 수 있어요.',
  })
}

export function answerCancellation(value: string) {
  if (!value || review.cancelPolicy === value) return
  review.cancelPolicy = value
  review.messages.push({ from: 'owner', message: value })
  review.messages.push({ from: 'assistant', message: '취소 조건을 업데이트했어요. 상세한 동작은 계약 전에 개발자와 확인할 수 있습니다.' })
}

export function resetConsultation() {
  review.messages.splice(1)
  review.brief = { title: '', reason: '', features: [] }
  review.cancelPolicy = ''
}

export function handoffToPosting() {
  const title = review.brief.title.trim()
  if (!title || !review.brief.features.length) return false
  const cancellation = review.brief.features.includes('온라인 예약') && review.cancelPolicy.trim()
  const reason = [review.brief.reason, cancellation ? '예약 취소 조건: ' + cancellation : ''].filter(Boolean).join('\n')
  try {
    sessionStorage.setItem(briefKey, JSON.stringify({ title, reason, features: review.brief.features }))
  } catch {
    return false
  }
  location.assign((import.meta.env.BASE_URL || '/') + '#/contact')
  return true
}

export const candidateDetails = [
  {
    id: 'booking' as const, name: people.booking.name, specialty: '예약 서비스·매장 운영 화면', image: 'booking',
    tech: ['Vue', 'Spring', 'MySQL'], project: people.booking.example,
    evidence: people.booking.evidence, fit: '고객 예약부터 점주의 승인·거절까지 연결한 사례가 있어요.',
    ask: '방문 전날 알림 발송과 문자 비용이 견적에 포함되는지 물어보세요.',
  },
  {
    id: 'web' as const, name: people.web.name, specialty: '문자 인증·고객 관리 화면', image: 'web',
    tech: ['React', 'Node.js', 'PostgreSQL'], project: people.web.example,
    evidence: people.web.evidence, fit: '휴대폰 인증과 매장 관리가 필요한 이번 의뢰에 관련 경험이 있어요.',
    ask: '메뉴 수정과 예약 승인 화면도 함께 만들 수 있는지 확인해 보세요.',
  },
]

export function analyzeChange(request: string) {
  const text = request.trim()
  if (!text) return
  review.checkedChange = text
  const mentionsReminder = /전날|리마인드|방문.*알림/.test(text)
  const negated = /필요\s*없|보내지\s*마|알림(?:은|을|이)?\s*(?:빼|제외)|문자(?:는|를|가)?\s*(?:빼|제외)/.test(text)
  review.changeKind = mentionsReminder && !negated
    ? 'additional'
    : /^(예약\s*)?(승인|거절)(.*)?(문자|알림)/.test(text) && !/추가|자동|수정|바꿔/.test(text)
      ? 'covered'
      : 'clarify'
  review.discussionReady = false
}

import { reactive } from 'vue'
import { confirmedChange, people, reminderText, type PersonId } from '../studio-content'
import { contractCriteria } from './inspection'

export const inJourney = Boolean(document.querySelector('[data-journey]'))
export const sampleHref = (version: number) => `${import.meta.env.BASE_URL}sample/?build=${version}`
export const consultationExample = '이탈리안 레스토랑을 운영하고 있어요. 전화 예약을 놓치는 일이 많아요. 메뉴 소개와 온라인 예약이 필요해요. 점주가 예약을 승인·거절하면 손님에게 결과를 문자로 알려 주세요.'
export const stages = ['/','/consult','/posting','/developers','/offer','/compare','/contract','/project','/analysis','/amend','/delivery','/inspection','/payment'] as const
export type Stage = typeof stages[number]
type Role = 'owner' | 'developer'
type Records<T> = Partial<Record<PersonId, T>>
type Answer = 'included' | 'excluded' | 'unknown'
export type Checks = Record<string, Answer>
interface Posting { title: string; shop: string; reason: string; features: string[]; budget: string; requestedDate: string; cancellation: string }
interface Offer { amount: number; days: number; remarks: string; features: Checks }
interface Revision { version: 1 | 2; amount: number; days: number; terms: string; features: string[]; excluded: string[]; reminder?: string }
type InspectionResult = 'pass' | 'fail' | 'help'
interface InspectionRecord { status: InspectionResult; observation: string; checkedBy: '의뢰인' }
interface InspectionHelp { itemId: string; question: string; answer?: string; evidence?: string }
interface Delivery { version: number; contractVersion: 1 | 2; notes: string; evidence: string; withDemoDefect: boolean; checks: Partial<Record<string, InspectionRecord>>; help: InspectionHelp[] }
interface Repair { deliveryVersion: number; contractVersion: 1 | 2; itemId: string; title: string; expected: string; observation: string; request: string; revisedVersion?: number }
export type ChangeKind = 'additional' | 'covered' | 'clarify'
interface ChangeReview { basis: Revision; consultation: string; kind: ChangeKind }
interface Payment { amount: number; method: string; status: 'pending' | 'confirmed' | 'disputed' }
type Agreement = { owner: boolean; developer: boolean }

const emptyAgreement = (): Agreement => ({ owner: false, developer: false })
const initial = () => ({
  current: '/' as Stage, unlocked: 1, role: 'owner' as Role, account: 'booking' as PersonId,
  posting: null as (Posting & { consultation: string }) | null, invites: {} as Records<{ hours: number; expires: number }>, offers: {} as Records<Offer>,
  candidate: null as PersonId | null, question: '', answer: '', terms: '',
  agreement: emptyAgreement(), revisions: [] as Revision[],
  updates: [] as string[], request: '', changeReview: null as ChangeReview | null,
  amendment: null as { amount: number; days: number; scope: string } | null, amendmentAgreement: emptyAgreement(),
  deliveries: [] as Delivery[], repairs: [] as Repair[],
  accepted: false, payments: [] as Payment[], complete: false, error: '',
})
export const journey = reactive(initial())
export const checkResultNames = { included: '포함', excluded: '제외', unknown: '확인 필요' } as const
export const ownerName = '의뢰인'
export const developerName = () => people[journey.candidate ?? journey.account].name
export const latestContract = () => journey.revisions.at(-1)
export const latestDelivery = () => journey.deliveries.at(-1)
export const pendingRepair = () => journey.repairs.find(repair => repair.revisedVersion === undefined)
export const participant = () => journey.role === 'owner' || journey.account === journey.candidate
export const currentOffer = () => journey.candidate ? journey.offers[journey.candidate] : undefined
export const amountFor = (status: Payment['status']) => journey.payments.filter(p => p.status === status).reduce((sum, p) => sum + p.amount, 0)
const integer = (input: number, min: number, max: number) => Number.isInteger(input) && input >= min && input <= max
function reject(message: string) { journey.error = message; return false }
function action() { journey.error = '' }

export function unlockStage(stage: Stage) {
  journey.unlocked = Math.max(journey.unlocked, stages.indexOf(stage))
}
export function goTo(stage: Stage) {
  journey.current = stage
  unlockStage(stage)
  action()
  return stage
}
export function resetJourney() { Object.assign(journey, initial()) }
export function selectRole(role: Role, candidate = journey.account) {
  journey.role = role
  journey.account = candidate
  action()
}
export function publish(post: Posting, consultationSource = '') {
  action()
  if (journey.role !== 'owner' || journey.posting) return reject('이 공고는 의뢰인이 처음 게시할 때 작성할 수 있어요.')
  if (!post.title.trim() || !post.shop.trim() || !post.reason.trim() || !post.budget || !post.features.length) return reject('제목, 매장 이름, 의뢰 내용, 예산과 필요한 기능을 확인해 주세요.')
  const excerpt = consultationSource.match(/[^.!?\n]*예약[^.!?\n]*(?:승인|거절)[^.!?\n]*문자[^.!?\n]*[.!?]?/)?.[0].trim() ?? ''
  journey.posting = { ...post, title: post.title.trim(), shop: post.shop.trim(), features: [...post.features], consultation: post.reason.includes(excerpt) ? excerpt : '' }
  return true
}
export const inviteStatus = (id: PersonId, now = Date.now()) => {
  if (journey.offers[id]) return 'submitted'
  const invitation = journey.invites[id]
  return !invitation ? 'none' : invitation.expires <= now ? 'expired' : 'pending'
}
export function invite(id: PersonId, hours: number) {
  action()
  if (journey.role !== 'owner' || !journey.posting || journey.candidate || journey.offers[id]) return reject('지금은 이 후보에게 새 지원 요청을 보낼 수 없어요.')
  if (!integer(hours, 1, 168)) return reject('응답 기한은 1~168시간에서 선택해 주세요.')
  journey.invites[id] = { hours, expires: Date.now() + hours * 3600000 }
  return true
}
export function submitOffer(amount: number, days: number, remarks: string, features: Checks) {
  action()
  const id = journey.account
  if (journey.role !== 'developer' || !journey.posting || journey.candidate || !['pending', 'submitted'].includes(inviteStatus(id))) return reject('응답 기한이 지나거나 협의가 시작되어 제안을 제출할 수 없어요.')
  if (!integer(amount, 1, 10000) || !integer(days, 1, 365) || !remarks.trim()) return reject('제안 금액, 개발 기간, 작업 설명을 입력해 주세요.')
  journey.offers[id] = { amount, days, remarks: remarks.trim(), features: { ...features } }
  return true
}
export function chooseOffer(id: PersonId) {
  action()
  if (journey.role !== 'owner' || !journey.offers[id] || journey.revisions.length) return reject('제출된 제안 중에서 협의할 개발자를 골라 주세요.')
  if (journey.candidate === id) return true
  journey.candidate = id
  journey.question = ''
  journey.answer = ''
  journey.terms = journey.posting?.cancellation ?? ''
  journey.agreement = emptyAgreement()
  return true
}
export function askQuestion(text: string) {
  action()
  if (journey.role !== 'owner' || !journey.candidate || journey.revisions.length || !text.trim()) return reject('계약 전에 확인할 질문을 입력해 주세요.')
  journey.question = text.trim()
  journey.answer = ''
  return true
}
export function answerQuestion(text: string) {
  action()
  if (journey.role !== 'developer' || journey.account !== journey.candidate || !journey.question || journey.revisions.length || !text.trim()) return reject('협의 중인 질문의 답변을 입력해 주세요.')
  journey.answer = text.trim()
  return true
}
export function saveTerms(terms: string) {
  action()
  if (journey.role !== 'owner' || !currentOffer() || journey.revisions.length || !terms.trim()) return reject('계약 초안에 반영할 조건을 입력해 주세요.')
  if (terms.trim() !== journey.terms) {
    journey.terms = terms.trim()
    journey.agreement = emptyAgreement()
  }
  return true
}
export function agreeContract() {
  action()
  const offer = currentOffer()
  if (!offer || journey.revisions.length || !journey.terms || (journey.role === 'developer' && journey.account !== journey.candidate)) return reject('이 계약 초안에 동의할 수 없어요.')
  journey.agreement[journey.role] = true
  if (journey.agreement.owner && journey.agreement.developer) {
    journey.revisions.push({ version: 1, amount: offer.amount, days: offer.days, terms: journey.terms, features: Object.keys(offer.features).filter(key => offer.features[key] === 'included'), excluded: Object.keys(offer.features).filter(key => offer.features[key] === 'excluded') })
  }
  return true
}
export function shareUpdate(message: string) {
  action()
  if (journey.role !== 'developer' || journey.account !== journey.candidate || !latestContract() || journey.complete || !message.trim()) return reject('공유할 진행 내용을 입력해 주세요.')
  journey.updates.push(message.trim())
  return true
}
export function submitRequest(text = reminderText, proposed: ChangeKind = 'clarify') {
  action()
  const basis = latestContract()
  if (journey.role !== 'owner' || basis?.version !== 1 || journey.deliveries.length || !text.trim()) return reject('현행 계약 v1과 요청 내용을 확인해 주세요.')
  const consultation = journey.posting?.consultation ?? ''
  if (text.trim() !== journey.request) {
    journey.request = text.trim()
    journey.amendment = null
    journey.amendmentAgreement = emptyAgreement()
  }
  const kind = basis.features.includes('문자 안내') && consultation ? proposed : 'clarify'
  journey.changeReview = { basis, consultation, kind }
  return true
}
export function submitAmendment(amount: number, days: number, scope: string) {
  action()
  if (!journey.request || latestContract()?.version !== 1 || journey.deliveries.length || journey.role !== 'developer' || !participant() || !integer(amount, 0, 10000) || !integer(days, 0, 365) || !scope.trim()) return reject('추가 금액·기간과 변경 조건을 확인해 주세요.')
  journey.amendment = { amount, days, scope: scope.trim() }
  journey.amendmentAgreement = emptyAgreement()
  return true
}
export function agreeAmendment() {
  action()
  const current = latestContract()
  const amendment = journey.amendment
  if (current?.version !== 1 || !amendment || journey.deliveries.length || !participant()) return reject('이 변경안에 동의할 수 없어요.')
  journey.amendmentAgreement[journey.role] = true
  if (journey.amendmentAgreement.owner && journey.amendmentAgreement.developer) {
    journey.revisions.push({ ...current, version: 2, amount: current.amount + amendment.amount, days: current.days + amendment.days, reminder: amendment.scope })
  }
  return true
}

export function submitDelivery(notes: string, evidence: string) {
  action()
  const contract = latestContract()
  const repair = pendingRepair()
  if (journey.role !== 'developer' || !participant() || !contract || journey.accepted || (!repair && journey.deliveries.length) || (repair && contract.version !== repair.contractVersion)) return reject('현재 상태에서는 납품본을 제출할 수 없어요.')
  if (!notes.trim() || !evidence.trim()) return reject('구현 내용과 검수할 증빙을 입력해 주세요.')
  const version = journey.deliveries.length + 1
  journey.deliveries.push({ version, contractVersion: contract.version, notes: notes.trim(), evidence: evidence.trim(), withDemoDefect: version === 1 && !!contract.reminder, checks: {}, help: [] })
  if (repair) repair.revisedVersion = version
  return true
}
export function sampleFor(delivery = latestDelivery()) {
  const contract = journey.revisions.find(revision => revision.version === delivery?.contractVersion)
  const hours = contract?.terms.match(/(\d{1,2})\s*시간\s*전/)?.[1] ?? '2'
  const options = new URLSearchParams({ cancellation: hours, notice: contract?.reminder ? '1' : '0' })
  return sampleHref(delivery?.version ?? 2) + '&' + options.toString()
}
export function recordInspection(id: string, status: InspectionResult, observation: string) {
  action()
  const delivery = latestDelivery()
  if (journey.role !== 'owner' || !delivery || pendingRepair() || journey.accepted || !inspectionItems(delivery).some(item => item.id === id)) return reject('현재 납품본에서 검수할 항목을 확인해 주세요.')
  if (status !== 'help' && delivery.help.some(entry => entry.itemId === id && !entry.answer)) return reject('개발자 답변을 받은 뒤 이 항목을 다시 확인해 주세요.')
  if (status === 'pass' && !observation.trim()) return reject('실제로 확인한 결과를 입력해 주세요.')
  delivery.checks[id] = { status, observation: observation.trim(), checkedBy: '의뢰인' }
  return true
}
export function askInspectionHelp(itemId: string, text: string) {
  action()
  const delivery = latestDelivery()
  if (journey.role !== 'owner' || journey.accepted || pendingRepair() || !delivery || delivery.checks[itemId]?.status !== 'help' || delivery.help.some(entry => entry.itemId === itemId && !entry.answer) || !text.trim()) return reject('도움이 필요한 검수 항목과 질문을 확인해 주세요.')
  delivery.help.push({ itemId, question: text.trim() })
  return true
}
export function answerInspectionHelp(itemId: string, text: string, evidence: string) {
  action()
  const entry = latestDelivery()?.help.find(item => item.itemId === itemId && !item.answer)
  if (journey.role !== 'developer' || !participant() || !entry || journey.accepted || pendingRepair() || !text.trim()) return reject('검수 질문에 대한 설명이나 증빙을 입력해 주세요.')
  entry.answer = text.trim()
  entry.evidence = evidence.trim()
  return true
}
export function requestRepair(itemId: string, request: string) {
  action()
  const delivery = latestDelivery()
  const item = inspectionItems(delivery).find(criterion => criterion.id === itemId)
  const record = delivery?.checks[itemId]
  if (journey.role !== 'owner' || pendingRepair() || journey.accepted || !delivery || !item || record?.status !== 'fail' || !record.observation || !request.trim()) return reject('수정 필요 항목과 실제 확인 내용을 기록해 주세요.')
  journey.repairs.push({ deliveryVersion: delivery.version, contractVersion: delivery.contractVersion, itemId, title: item.title, expected: item.expected, observation: record.observation, request: request.trim() })
  return true
}
export function acceptDelivery() {
  action()
  const delivery = latestDelivery()
  if (journey.role !== 'owner' || journey.accepted || !delivery || !inspectionReady(delivery)) return reject('시연 필수 항목의 실제 확인 결과와 답변을 모두 확인해 주세요.')
  journey.accepted = true
  return true
}
export function recordPayment(amount: number, method: string) {
  action()
  const room = (latestContract()?.amount ?? 0) - amountFor('pending') - amountFor('confirmed')
  if (journey.role !== 'owner' || !journey.accepted || journey.complete || !integer(amount, 1, room) || !method.trim()) return reject('남은 금액 범위에서 지급액과 방식을 확인해 주세요.')
  journey.payments.push({ amount, method: method.trim(), status: 'pending' })
  return true
}
export function respondPayment(index: number, status: 'confirmed' | 'disputed') {
  action()
  const entry = journey.payments[index]
  if (journey.role !== 'developer' || journey.account !== journey.candidate || !entry || entry.status !== 'pending') return reject('수령 확인을 기다리는 지급 기록을 선택해 주세요.')
  entry.status = status
  return true
}
export function finishProject() {
  action()
  if (journey.role !== 'owner' || !journey.accepted || amountFor('confirmed') !== latestContract()?.amount || amountFor('pending') > 0) return reject('검수와 계약금 전액 수령을 확인한 뒤 완료할 수 있어요.')
  journey.complete = true
  return true
}

export const budgetOptions = ['100만 원 미만', '100–300만 원', '300–500만 원', '500만 원 이상']
export const defaultAmendment = { amount: 30, days: 3, scope: confirmedChange }
export const defaultTerms = '확정 예약은 방문 2시간 전까지 직접 취소할 수 있고, 이후에는 가게에 전화하도록 안내합니다.'
export const inspectionContract = (delivery?: Delivery) => delivery ? journey.revisions.find(revision => revision.version === delivery.contractVersion) : latestContract()
export const inspectionItems = (delivery?: Delivery) => contractCriteria(inspectionContract(delivery))
export function inspectionReady(delivery: Delivery) {
  const items = inspectionItems(delivery)
  return !pendingRepair() && items.length > 0 && delivery.help.every(entry => entry.answer) && items.every(item => {
    const result = delivery.checks[item.id]
    return result?.status === 'pass' && Boolean(result.observation)
  })
}

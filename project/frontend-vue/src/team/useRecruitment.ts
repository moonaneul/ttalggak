import { computed, ref, watch } from 'vue'
import { useAuthStore } from './auth-store'
import { canStartTrade } from './access'
import { api, ApiError, post } from './change-api'
import { allPages, basis, getApplication, latestOffer, publicListings, publicPosting, threads } from './recruitment'
import type { Answer, Application, ApplicationDraft, Listing, Offer, Posting, Thread } from './recruitment'

export type RecruitmentMode = 'browse' | 'posted' | 'applied'

export function useRecruitment(mode: RecruitmentMode, options: { postingId?: string; applicationId?: string; invitationId?: string }) {
  type Summary = Pick<Application, 'applicationId' | 'postingId' | 'applicantId' | 'quoteAmountWon' | 'durationDays' | 'status'>
  const board = ref<Listing[]>([])
  const mine = ref<Listing[]>([])
  const sent = ref<Summary[]>([])
  const received = ref<Summary[]>([])
  const postingTitles = ref<Record<string,string>>({})
  const current = ref<Posting>()
  const application = ref<Application>()
  const offer = ref<Offer | null>()
  const questions = ref<Thread[]>([])
  const busy = ref(false)
  const message = ref('')
  const error = ref('')
  const search = ref('')
  const expandedResults = ref<Listing[] | null>(null)
  const searchError = ref('')
  watch(search, () => { expandedResults.value = null; searchError.value = '' }, { flush: 'sync' })
  async function searchDetails() {
    const query = search.value.trim()
    if (!query || mode !== 'browse' || busy.value) return
    searchError.value = ''
    busy.value = true
    try {
      const rows = await publicListings(query)
      if (query === search.value.trim()) expandedResults.value = rows
    } catch {
      searchError.value = '본문과 요구사항을 검색하지 못했습니다. 제목 검색 결과를 표시합니다.'
      expandedResults.value = null
    } finally { busy.value = false }
  }
  const auth = useAuthStore()
  const guest = computed(() => !auth.member)
  const publicOnly = computed(() => auth.member?.accountType !== 'USER')
  const canWrite = computed(() => canStartTrade(auth.member))
  const owner = computed(() => mode === 'posted' || mine.value.some(row => row.postingId === current.value?.postingId))
  const submitted = computed(() => sent.value.find(row => row.postingId === current.value?.postingId))
  const listings = computed(() => {
    if (expandedResults.value) return expandedResults.value
    const term = search.value.trim().toLowerCase()
    return term ? board.value.filter(row => row.title.toLowerCase().includes(term)) : board.value
  })
  const unresolved = computed(() => {
    const app = application.value
    if (!app) return []
    return current.value?.items.filter(item => {
      const answer = app.answers.find(row => row.itemId === item.itemId)
      if (item.state === 'EXCLUDED' || answer?.state === 'EXCLUDED') return false
      if (item.state === 'KNOWN' && answer?.state === 'INCLUDED') return false
      return !questions.value.some(t => t.itemId === item.itemId && t.basisCurrent && t.status === 'ANSWERED' && t.latestReply)
    }) ?? []
  })
  const expires = ref('')
  const question = ref('')
  const itemId = ref('')
  const reply = ref({ threadId: '', answer: '', proposedTerm: '', additionalAmountWon: 0, additionalDays: 0 })
  const answers = ref<Answer[]>([])
  const blank = (): ApplicationDraft => ({ quoteAmountWon: null, durationDays: null,
    availableStartDate: '', workPlan: '', additionalCosts: '' })
  const form = ref(blank())
  const labels: Record<string, string> = {
    OPEN: '모집 중', MATCHED: '선정 완료', EXPIRED: '기한 만료', CANCELED: '취소', CLOSED: '마감', PAUSED: '모집 중지',
    SUBMITTED: '지원 완료', ACCEPTED: '수락', SELECTED: '선정', DECLINED: '거절', PENDING: '응답 대기',
    INCLUDED: '포함', EXCLUDED: '제외', DISCUSS: '협의', UNANSWERED: '미답변', KNOWN: '정해짐', UNDECIDED: '미정',
  }
  const time = (value: string) => new Date(value).toLocaleString('ko-KR', { dateStyle: 'medium', timeStyle: 'short' })
  const money = (value: number) => value.toLocaleString('ko-KR') + '원'
  const title = (id: string) => current.value?.items.find(i => i.itemId === id)?.title ?? '#' + id
  let pending: { signature: string; key: string } | undefined
  async function send<T>(path: string, body: object) {
    const signature = JSON.stringify([path, body])
    if (pending?.signature !== signature) pending = { signature, key: crypto.randomUUID() }
    const result = await post<T>(path, body, pending.key)
    pending = undefined
    return result
  }
  async function run(work: () => Promise<void>) {
    if (busy.value) return
    busy.value = true
    message.value = error.value = ''
    try { await work() }
    catch (cause) {
      const code = cause instanceof ApiError ? cause.code : ''
      if (publicOnly.value) {
        error.value = code === 'RESOURCE_NOT_FOUND' || (cause instanceof ApiError && cause.status === 404)
          ? '이 공고는 더 이상 공개되지 않거나 존재하지 않아요.'
          : '공고를 불러오지 못했어요. 연결을 확인한 뒤 다시 시도해 주세요.'
        return
      }
      error.value = ({
        RESOURCE_NOT_FOUND: '해당 공고나 지원서를 이 화면에서 열 수 없어요.',
        NEW_TRADE_NOT_ALLOWED: '현재 계정은 새 지원이나 선정 요청을 진행할 수 없어요.',
        PROFILE_REQUIRED: '먼저 개발자 프로필을 저장해 주세요.',
        APPLICATION_EXISTS: '이미 지원했어요. 내 지원에서 확인해 주세요.',
        STATE_CONFLICT: '공고 상태나 진행 중인 선정 요청을 확인해 주세요.',
        STALE_REVISION: '내용이 변경됐어요. 목록을 새로고침하고 다시 확인해 주세요.',
        VALIDATION_FAILED: '금액, 기간과 필수 입력 내용을 확인해 주세요.',
      } as Record<string,string>)[code] ?? '처리 결과를 확인하지 못했어요. 목록을 새로고침해 주세요.'
    } finally { busy.value = false }
  }
  function close() {
    current.value = application.value = offer.value = undefined
    questions.value = []
    error.value = message.value = ''
  }
  async function reload() {
    close()
    expandedResults.value = null
    searchError.value = ''
    if (publicOnly.value) {
      if (mode !== 'browse') return
      board.value = []
      if (options.postingId) current.value = await publicPosting(options.postingId)
      else board.value = await publicListings()
      return
    }
    if (mode === 'posted') {
      const id = options.postingId
      if (!id) return
      await open(id)
      if (options.applicationId && received.value.some(row => row.applicationId === options.applicationId)) {
        await inspect(options.applicationId)
      }
      return
    }
    if (mode === 'browse') {
      const [publicRows, own, applications] = await Promise.all([allPages<Listing>('/postings'),
        allPages<Listing>('/members/me/postings'), allPages<Summary>('/members/me/applications')])
      board.value = publicRows
      mine.value = own
      sent.value = applications
      if (options.postingId) await open(options.postingId)
      return
    }
    const applications = await allPages<Summary>('/members/me/applications')
    const titles: Record<string, string> = {}
    await Promise.all(applications.map(async ({ postingId }) => {
      try {
        titles[postingId] = (await api<Posting>('/postings/' + postingId)).title
      } catch (cause) {
        if (!(cause instanceof ApiError && cause.code === 'RESOURCE_NOT_FOUND')) throw cause
      }
    }))
    postingTitles.value = titles
    sent.value = applications
    if (!options.applicationId) return
    const selected = applications.find(row => row.applicationId === options.applicationId)
    if (!selected) {
      error.value = '내 지원에서 해당 지원서를 찾을 수 없어요.'
      return
    }
    await open(selected.postingId)
  }
  async function inspect(id: string) {
    const [app, latest, list] = await Promise.all([getApplication(id), latestOffer(id), threads(id)])
    application.value = app
    offer.value = latest
    questions.value = list
    expires.value = question.value = itemId.value = reply.value.threadId = ''
  }
  async function open(id: string) {
    application.value = current.value = undefined
    if (mode === 'posted') {
      // Load the owner-only collection before displaying any management controls.
      received.value = await allPages<Summary>('/postings/' + id + '/applications')
    }
    const posting = await api<Posting>('/postings/' + id)
    current.value = posting
    if (mode !== 'posted' && !owner.value && submitted.value) await inspect(submitted.value.applicationId)
    else if (mode === 'browse' && !owner.value) {
      form.value = blank()
      answers.value = posting.items.map(i => ({ itemId: i.itemId, state: i.state === 'EXCLUDED' ? 'EXCLUDED' : 'DISCUSS', text: '' }))
    }
  }
  function apply(p: Posting) {
    if (mode !== 'browse' || !canWrite.value || owner.value) return
    return run(async () => {
      if (answers.value.every(row => row.state === 'EXCLUDED')) {
        error.value = '작업할 항목을 한 개 이상 포함하거나 협의해 주세요.'
        return
      }
      const a = await send<Application>('/postings/' + p.postingId + '/applications', {
        ...form.value,
        invitationId: options.postingId === p.postingId ? options.invitationId : undefined,
        availableStartDate: form.value.availableStartDate || null, postingRevisionId: p.postingRevisionId,
        answers: answers.value.map(row => ({ ...row, text: row.text.trim() || null })),
      })
      sent.value.unshift(a)
      await inspect(a.applicationId)
      message.value = '지원서를 제출했어요.'
    })
  }
  function select(a: Application, p: Posting) {
    if (mode !== 'posted' || !canWrite.value) return
    return run(async () => {
      if (!(Date.parse(expires.value) > Date.now())) {
        error.value = '응답 기한은 현재 시각 이후로 정해 주세요.'
        return
      }
      offer.value = await send<Offer>('/postings/' + p.postingId + '/selection-offers', {
        ...basis(a), applicationId: a.applicationId, expectedPostingVersion: p.rowVersion, expiresAt: new Date(expires.value).toISOString(),
      })
    })
  }
  function decide(o: Offer, action: 'accept' | 'decline' | 'cancel') {
    return run(async () => {
      const body = action === 'accept' ? { postingRevisionId: o.postingRevisionId,
        applicationRevisionId: o.applicationRevisionId, expectedApplicationVersion: o.currentApplicationVersion } : {}
      offer.value = await send<Offer>('/selection-offers/' + o.offerId + '/' + action, body)
      await open(application.value!.postingId)
    })
  }
  function ask(a: Application) {
    return run(async () => {
      await send('/applications/' + a.applicationId + '/clarifications', { ...basis(a), itemId: itemId.value, question: question.value })
      await inspect(a.applicationId)
    })
  }
  function answer(a: Application, t: Thread) {
    return run(async () => {
      const { answer, proposedTerm, additionalAmountWon, additionalDays } = reply.value
      await send('/clarifications/' + t.threadId + '/replies', {
        ...basis(a), expectedVersion: t.rowVersion, answer, proposedTerm, additionalAmountWon, additionalDays,
      })
      await inspect(a.applicationId)
    })
  }
  return {
    guest, publicOnly, expandedResults, searchError, searchDetails,
    application, offer, current, owner, submitted, canWrite, received, busy, message, error, search, listings, unresolved,
    expires, question, itemId, reply, answers, form, labels, time, money, title, sent, postingTitles, questions,
    run, reload, inspect, open, close, apply, select, decide, ask, answer,
  }
}

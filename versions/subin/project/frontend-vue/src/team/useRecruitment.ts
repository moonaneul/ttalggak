import { computed, ref, watch } from 'vue'
import { useAuthStore } from './auth-store'
import { publicGet } from './session-api-client'
import { canStartTrade, isOpenForRecruitment } from './access'
import { api, ApiError, myProfile, post } from './change-api'
import { allPages, answerLabels, applicationLabels, basis, getApplication, getSelectionOffer, latestOffer, publicPosting, threads } from './recruitment'
import type { Answer, Application, ApplicationDraft, ApplicationSummary, Listing, Offer, Posting, Thread } from './recruitment'

export type RecruitmentMode = 'browse' | 'posted' | 'applied'

export function useRecruitment(mode: RecruitmentMode, options: {
  postingId?: string; applicationId?: string; invitationId?: string; offerId?: string
}) {
  const board = ref<Listing[]>([])
  const recruitmentStatus = ref<'OPEN' | 'ENDED'>('OPEN')
  const sort = ref<'LATEST' | 'DEADLINE'>('LATEST')
  const titleCursor = ref<string | null>(null)
  const detailCursor = ref<string | null>(null)
  const mine = ref<Listing[]>([])
  const sent = ref<ApplicationSummary[]>([])
  const received = ref<ApplicationSummary[]>([])
  const postingTitles = ref<Record<string,string>>({})
  const current = ref<Posting>()
  const hasProfile = ref<boolean | null>(null)
  const application = ref<Application>()
  const offer = ref<Offer | null>()
  const historicalOffer = ref<Offer>()
  const questions = ref<Thread[]>([])
  const busy = ref(false)
  const message = ref('')
  const error = ref('')
  const failureCode = ref('')
  const directInstead = ref(false)
  const search = ref('')
  const expandedResults = ref<Listing[] | null>(null)
  const searchError = ref('')
  const boardCursor = computed(() => expandedResults.value ? detailCursor.value : titleCursor.value)
  watch(search, () => { expandedResults.value = null; detailCursor.value = null; searchError.value = '' }, { flush: 'sync' })
  async function searchDetails() {
    const query = search.value.trim()
    if (!query || mode !== 'browse' || busy.value) return
    searchError.value = ''
    busy.value = true
    try {
      await loadBoard(recruitmentStatus.value, sort.value, false, query)
    } catch {
      searchError.value = '본문과 요구사항을 검색하지 못했습니다. 제목 검색 결과를 표시합니다.'
      expandedResults.value = null
    } finally { busy.value = false }
  }
  const auth = useAuthStore()
  const guest = computed(() => !auth.member)
  const publicOnly = computed(() => auth.member?.accountType !== 'USER')
  const canWrite = computed(() => canStartTrade(auth.member))
  const ownPostings = computed(() => new Set(mine.value.map(row => row.postingId)))
  const owner = computed(() => mode === 'posted' || ownPostings.value.has(current.value?.postingId ?? ''))
  const sentByPosting = computed(() => new Map(sent.value.map(row => [row.postingId, row])))
  const submitted = computed(() => current.value && sentByPosting.value.get(current.value.postingId))
  const canWithdraw = computed(() => {
    const app = application.value
    return !owner.value && !!app && !historicalOffer.value && offer.value?.status !== 'PENDING'
      && !offer.value?.workspaceId
      && app.applicantId === auth.member?.memberId && ['SUBMITTED', 'RECONFIRM'].includes(app.status)
  })
  const canRevise = computed(() => {
    const posting = current.value
    return canWithdraw.value && canWrite.value && !!posting && posting.matchingRoutes?.length !== 0 && isOpenForRecruitment(posting)
  })
  const canResubmit = computed(() => canRevise.value && application.value?.status === 'RECONFIRM')
  const listings = computed(() => {
    const term = search.value.trim().toLowerCase()
    const rows = expandedResults.value ?? (term ? board.value.filter(row => row.title.toLowerCase().includes(term)) : board.value)
    return rows.map(row => ({ ...row, myApplication: sentByPosting.value.get(row.postingId),
      isMine: ownPostings.value.has(row.postingId) }))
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
    OPEN: '모집 중', MATCHED: '모집 완료', EXPIRED: '기한 만료', CANCELED: '취소', CLOSED: '마감', PAUSED: '모집 중지',
    ACCEPTED: '수락', SELECTED: '선정', DECLINED: '거절', PENDING: '응답 대기',
    ...answerLabels, KNOWN: '정해짐', UNDECIDED: '미정',
  }
  const time = (value: string) => new Date(value).toLocaleString('ko-KR', { dateStyle: 'medium', timeStyle: 'short', timeZone: 'Asia/Seoul' })
  const money = (value: number) => value.toLocaleString('ko-KR') + '원'
  const title = (id: string) => application.value?.itemTitles?.[id] ?? current.value?.items.find(i => i.itemId === id)?.title ?? '이전 공고 항목'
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
    message.value = error.value = failureCode.value = ''
    try { await work() }
    catch (cause) {
      const code = cause instanceof ApiError ? cause.code : ''
      failureCode.value = code
      if (publicOnly.value) {
        error.value = code === 'RESOURCE_NOT_FOUND' || (cause instanceof ApiError && cause.status === 404)
          ? '이 공고는 더 이상 공개되지 않거나 존재하지 않아요.'
          : '공고를 불러오지 못했어요. 연결을 확인한 뒤 다시 시도해 주세요.'
        return
      }
      error.value = ({
        RESOURCE_NOT_FOUND: '해당 공고나 지원서를 이 화면에서 열 수 없어요.',
        NEW_TRADE_NOT_ALLOWED: '현재 계정은 새 지원이나 선정 요청을 진행할 수 없어요.',
        INVITATION_NOT_PENDING: '지원 요청의 응답 기한이 지났거나 이미 처리된 요청이에요. 받은 지원 요청에서 상태를 확인해 주세요. 아직 모집 중이면 직접 지원할 수 있어요.',
        PROFILE_REQUIRED: '먼저 개발자 프로필을 저장해 주세요.',
        APPLICATION_EXISTS: '이미 지원했어요. 내 지원에서 확인해 주세요.',
        POSTING_NOT_OPEN: '모집 중인 공고에서만 지원서를 제출할 수 있어요.',
        STATE_CONFLICT: '공고 상태나 진행 중인 선정 요청을 확인해 주세요.',
        STALE_REVISION: '내용이 변경됐어요. 목록을 새로고침하고 다시 확인해 주세요.',
        VALIDATION_FAILED: '금액, 기간과 필수 입력 내용을 확인해 주세요.',
      } as Record<string,string>)[code] ?? '처리 결과를 확인하지 못했어요. 목록을 새로고침해 주세요.'
    } finally { busy.value = false }
  }
  function close() {
    current.value = application.value = offer.value = undefined
    historicalOffer.value = undefined
    questions.value = []
    error.value = message.value = failureCode.value = ''
  }
  async function linkedOffer() {
    if (!options.offerId) return
    const requested = await getSelectionOffer(options.offerId)
    if ((options.applicationId && options.applicationId !== requested.applicationId)
        || (options.postingId && options.postingId !== requested.postingId)) {
      throw new ApiError(404, 'RESOURCE_NOT_FOUND')
    }
    return requested
  }
  async function loadBoard(status: 'OPEN' | 'ENDED', order = sort.value, more = false,
    term = expandedResults.value ? search.value.trim() : '') {
    const query = new URLSearchParams({ status, sort: order, limit: '12' })
    if (term) query.set('q', term)
    if (more) {
      if (!boardCursor.value || status !== recruitmentStatus.value || order !== sort.value) return
      query.set('cursor', boardCursor.value)
    }
    const read = (params: URLSearchParams) =>
      publicGet<{ items: Listing[]; nextCursor: string | null }>('/postings?' + params)
    const active = (row: Listing) => status === 'OPEN' ? isOpenForRecruitment(row) : ['EXPIRED', 'MATCHED'].includes(row.status)
    // Clearing a text search must restore the same order and status, never a cursor from a different query.
    const refreshTitles = term && (status !== recruitmentStatus.value || order !== sort.value)
    const [page, titles] = await Promise.all([read(query), refreshTitles
      ? read(new URLSearchParams({ status, sort: order, limit: '12' })) : undefined])
    if (term && term !== search.value.trim()) return
    const rows = page.items.filter(active)
    const prior = more ? (term ? expandedResults.value ?? [] : board.value) : []
    const existing = new Set(prior.map(row => row.postingId))
    const next = [...prior, ...rows.filter(row => !existing.has(row.postingId))]
    if (titles) {
      board.value = titles.items.filter(active)
      titleCursor.value = titles.nextCursor
    }
    if (term) {
      expandedResults.value = next
      detailCursor.value = page.nextCursor
    } else {
      board.value = next
      titleCursor.value = page.nextCursor
      expandedResults.value = null
      detailCursor.value = null
    }
    searchError.value = ''
    recruitmentStatus.value = status
    sort.value = order
  }
  async function reload() {
    close()
    expandedResults.value = null
    searchError.value = ''
    if (publicOnly.value) {
      if (mode !== 'browse') return
      board.value = []
      if (options.postingId) current.value = await publicPosting(options.postingId)
      else await loadBoard('OPEN')
      return
    }
    if (mode === 'posted') {
      const requested = await linkedOffer()
      const id = options.postingId ?? requested?.postingId
      if (!id) throw new ApiError(404, 'RESOURCE_NOT_FOUND')
      await open(id)
      const applicationId = requested?.applicationId ?? options.applicationId
      if (applicationId && received.value.some(row => row.applicationId === applicationId)) {
        await inspect(applicationId, requested)
      } else if (requested) {
        throw new ApiError(404, 'RESOURCE_NOT_FOUND')
      }
      return
    }
    if (mode === 'browse') {
      const [, own, applications] = await Promise.all([loadBoard(recruitmentStatus.value),
        auth.member ? allPages<Listing>('/members/me/postings') : Promise.resolve([]),
        auth.member ? allPages<ApplicationSummary>('/members/me/applications') : Promise.resolve([])])
      mine.value = own
      sent.value = applications
      if (options.postingId) await open(options.postingId)
      return
    }
    const applications = await allPages<ApplicationSummary>('/members/me/applications')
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
    const requested = await linkedOffer()
    const applicationId = requested?.applicationId ?? options.applicationId
    if (!applicationId) return
    const selected = applications.find(row => row.applicationId === applicationId)
    if (!selected) {
      error.value = '내 지원에서 해당 지원서를 찾을 수 없어요.'
      return
    }
    await open(selected.postingId, requested)
  }
  async function inspect(id: string, requested?: Offer) {
    const [app, latest, list] = await Promise.all([getApplication(id), latestOffer(id), threads(id)])
    if (requested && (requested.applicationId !== app.applicationId || requested.postingId !== app.postingId)) {
      throw new ApiError(404, 'RESOURCE_NOT_FOUND')
    }
    application.value = app
    offer.value = latest
    if (!owner.value) {
      sent.value = sent.value.map(row => row.applicationId === app.applicationId ? {
        ...row, status: app.status, closeReason: app.closeReason,
        pendingSelection: latest?.status === 'PENDING' && latest.basisCurrent ? latest : null,
      } : row)
    }
    historicalOffer.value = requested && requested.offerId !== latest?.offerId ? requested : undefined
    questions.value = list
    const due = new Date()
    due.setDate(due.getDate() + 3)
    expires.value = new Date(due.getTime() - due.getTimezoneOffset() * 60000).toISOString().slice(0, 16)
    question.value = itemId.value = reply.value.threadId = ''
    return app
  }
  async function open(id: string, requested?: Offer) {
    directInstead.value = false
    hasProfile.value = null
    application.value = current.value = undefined
    historicalOffer.value = undefined
    if (mode === 'posted') {
      // Load the owner-only collection before displaying any management controls.
      received.value = await allPages<ApplicationSummary>('/postings/' + id + '/applications')
    }
    const posting = await (auth.member ? api<Posting>('/postings/' + id) : publicGet<Posting>('/postings/' + id))
    current.value = posting
    if (mode === 'browse' && !owner.value && canWrite.value && !submitted.value && posting.matchingRoutes?.length !== 0 && isOpenForRecruitment(posting)) {
      hasProfile.value = await myProfile().then(Boolean).catch(() => null)
    }
    if (mode !== 'posted' && !owner.value) {
      const existing = submitted.value
      const previous = existing ? await inspect(existing.applicationId, requested) : undefined
      form.value = previous && ['SUBMITTED', 'RECONFIRM'].includes(previous.status) ? {
        quoteAmountWon: previous.quoteAmountWon, durationDays: previous.durationDays,
        availableStartDate: previous.availableStartDate ?? '', workPlan: previous.workPlan, additionalCosts: previous.additionalCosts,
      } : blank()
      const priorAnswers = previous?.postingRevisionId === posting.postingRevisionId
        ? new Map(previous.answers.map(answer => [answer.itemId, answer])) : undefined
      answers.value = posting.items.map(item => {
        const answer = priorAnswers?.get(item.itemId)
        return { itemId: item.itemId, state: answer?.state ?? (item.state === 'EXCLUDED' ? 'EXCLUDED' : 'DISCUSS'),
          text: answer?.text ?? '' }
      })
    }
  }
  function applicationPayload(p: Posting) {
    if (answers.value.every(row => row.state === 'EXCLUDED')) {
      error.value = '작업할 항목을 한 개 이상 포함하거나 협의해 주세요.'
      return
    }
    return {
      ...form.value, availableStartDate: form.value.availableStartDate || null, postingRevisionId: p.postingRevisionId,
      answers: answers.value.map(row => ({ ...row, text: row.state === 'UNANSWERED' ? null : row.text.trim() || null })),
    }
  }
  function prepareDirectApplication() {
    if (busy.value || failureCode.value !== 'INVITATION_NOT_PENDING' || !options.invitationId
        || !current.value || !isOpenForRecruitment(current.value) || submitted.value || !canWrite.value) return
    directInstead.value = true
    failureCode.value = error.value = ''
    message.value = '직접 지원으로 전환했어요. 작성한 내용을 다시 확인하고 지원서를 제출해 주세요.'
  }
  function apply(p: Posting) {
    if (mode !== 'browse' || !canWrite.value || owner.value || p.matchingRoutes?.length === 0) return
    return run(async () => {
      const payload = applicationPayload(p)
      if (!payload) return
      const a = await send<Application>('/postings/' + p.postingId + '/applications', {
        ...payload,
        invitationId: !directInstead.value && options.postingId === p.postingId ? options.invitationId : undefined,
      })
      sent.value.unshift(a)
      await inspect(a.applicationId)
      message.value = '지원서를 제출했어요.'
    })
  }
  function revise(p: Posting, confirmed: boolean) {
    const previous = application.value
    if (!canRevise.value || !previous || !confirmed) return
    const reconfirming = canResubmit.value
    return run(async () => {
      const payload = applicationPayload(p)
      if (!payload) return
      const saved = await send<Application>('/applications/' + previous.applicationId + '/revisions', {
        ...payload, expectedApplicationVersion: previous.rowVersion, baseApplicationRevisionId: previous.applicationRevisionId,
        confirmCurrentPosting: true,
      })
      sent.value = sent.value.map(row => row.applicationId === saved.applicationId ? saved : row)
      application.value = saved
      offer.value = null
      questions.value = questions.value.map(thread => ({ ...thread, basisCurrent: false }))
      message.value = reconfirming ? '최신 공고 기준으로 지원서를 다시 제출했어요.' : '수정한 지원서를 제출했어요.'
    })
  }
  function withdraw(reason: string) {
    const previous = application.value
    if (!canWithdraw.value || !previous || !reason.trim()) return
    return run(async () => {
      const saved = await send<Application>('/applications/' + previous.applicationId + '/withdraw', {
        expectedApplicationVersion: previous.rowVersion, baseApplicationRevisionId: previous.applicationRevisionId,
        reason: reason.trim(),
      })
      sent.value = sent.value.map(row => row.applicationId === saved.applicationId ? saved : row)
      application.value = saved
      offer.value = null
      questions.value = questions.value.map(thread => ({ ...thread, basisCurrent: false }))
      message.value = '지원을 철회했어요.'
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
      received.value = received.value.map(row => row.applicationId === a.applicationId
        ? { ...row, pendingSelection: offer.value }
        : row)
    })
  }
  function decide(o: Offer, action: 'accept' | 'decline' | 'cancel') {
    const app = application.value
    if (!app || historicalOffer.value || o.applicationId !== app.applicationId) return
    return run(async () => {
      const body = action === 'accept' ? { postingRevisionId: o.postingRevisionId,
        applicationRevisionId: o.applicationRevisionId, expectedApplicationVersion: o.currentApplicationVersion } : {}
      offer.value = await send<Offer>('/selection-offers/' + o.offerId + '/' + action, body)
      await open(app.postingId)
      if (mode === 'posted') await inspect(app.applicationId)
      message.value = {
        accept: '선정 요청을 수락했어요. 계약 협의를 시작할 수 있어요.',
        decline: '선정 요청을 거절했어요.',
        cancel: '선정 요청을 취소했어요.',
      }[action]
    })
  }
  function ask(a: Application) {
    return run(async () => {
      await send('/applications/' + a.applicationId + '/clarifications', { ...basis(a), itemId: itemId.value, question: question.value })
      await inspect(a.applicationId)
    })
  }
  function cancelQuestion(a: Application, thread: Thread) {
    if (!owner.value || thread.status !== 'OPEN') return
    return run(async () => {
      await send('/clarifications/' + thread.threadId + '/cancel', { expectedVersion: thread.rowVersion })
      await inspect(a.applicationId)
      message.value = '질문을 취소했어요.'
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
    guest, publicOnly, failureCode, directInstead, prepareDirectApplication, expandedResults, searchError, searchDetails,
    application, offer, historicalOffer, current, owner, recruitmentStatus, sort, boardCursor, loadBoard, submitted, hasProfile, canWrite, canRevise, canResubmit, canWithdraw, received, busy, message, error, search, listings, unresolved,
    expires, question, itemId, reply, answers, form, labels, applicationLabels, time, money, title, sent, postingTitles, questions,
    run, reload, inspect, open, close, apply, revise, withdraw, select, decide, ask, answer, cancelQuestion,
  }
}

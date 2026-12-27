import { computed, onMounted, onUnmounted, ref } from 'vue'
import { onProfileReturn, watchPublicVersions } from './profileUpdates'
import { useAuthStore } from '../auth-store'
import { developerProfile, type Policy, type PublicDeveloperProfile } from '../change-api'
import { canStartTrade, isOpenForRecruitment } from '../access'
import { allPages, type Posting } from '../recruitment'
import { ApiError, request } from '../session-api-client'
import {
  canRequestCandidate, getRecommendation, getRecommendationPolicy, revokeRecommendation, sendSupportRequest, startRecommendation,
  type Recommendation, type SupportRequest,
} from './matching-api'

export function useRecommendations(id: string) {
  const auth = useAuthStore()
  const posting = ref<Posting>()
  const result = ref<Recommendation>()
  const policy = ref<Policy>()
  const consent = ref(false)
  const busy = ref(false)
  const checking = ref(false)
  let refreshQueued = false
  const pending = ref(false)
  const error = ref('')
  const notice = ref('')
  const sent = ref<SupportRequest[]>([])
  const manualProfile = ref<PublicDeveloperProfile | null>()
  // Remember the ID only while the same manual lookup is open, never its content.
  let lastPublicLookup = ''
  let visibilityEpoch = 0
  function openedLookup() {
    return manualProfile.value === undefined ? '' : manualProfile.value?.memberId ?? lastPublicLookup
  }
  const hasSent = (memberId: string) => {
    const candidate = result.value?.developers.find(row => row.memberId === memberId)
    // Prefer the newest server status after a cancellation or a new submission.
    if (candidate && (candidate.application || candidate.supportRequest)) return !canRequestCandidate(candidate)
    return sent.value.some(row => row.recipientId === memberId
      && (row.status === 'APPLIED' || (row.status === 'PENDING' && Date.parse(row.expiresAt) > Date.now())))
  }
  const canManage = computed(() => {
    const current = posting.value
    return canStartTrade(auth.member) && !!current && isOpenForRecruitment(current)
  })
  let timer: ReturnType<typeof setTimeout> | undefined
  let disposed = false
  let attempt: { signature: string; key: string } | undefined

  function keyFor(body: unknown) {
    const signature = JSON.stringify(body)
    if (attempt?.signature !== signature) attempt = { signature, key: crypto.randomUUID() }
    return attempt.key
  }
  function track(value: Recommendation) {
    result.value = value
    pending.value = value.job?.status === 'PENDING' || value.job?.status === 'RUNNING'
  }
  function clearPage() {
    posting.value = result.value = policy.value = undefined
    pending.value = false
    manualProfile.value = undefined
    sent.value = []
  }
  async function run(work: () => Promise<void>) {
    if (busy.value) return
    clearTimeout(timer)
    busy.value = true
    error.value = ''
    try {
      await work()
      if (pending.value && !disposed) timer = setTimeout(refresh, 2500)
    } catch (cause) {
      const code = cause instanceof ApiError ? cause.code : ''
      if (code === 'RESOURCE_NOT_FOUND' || code === 'ACTION_NOT_ALLOWED') {
        clearPage()
        error.value = '공고를 올린 의뢰인만 이 화면을 열 수 있어요.'
      } else if (code === 'NO_ELIGIBLE_CANDIDATES') { error.value = '지금 추천할 수 있는 개발자가 없어요. 아래에서 개발자 ID로 공개 프로필을 직접 조회해 보세요.'
      } else if (code === 'AI_ALREADY_RUNNING') {
        pending.value = true
        if (!disposed) timer = setTimeout(refresh, 1000)
      } else if (code === 'RATE_LIMITED') {
        error.value = '오늘의 추천 요청 한도에 도달했어요.'
      } else if (code === 'INVITATION_ALREADY_PENDING') {
        error.value = '이 개발자에게 보낸 지원 요청이 이미 응답 대기 중이에요.'
      } else if (code === 'DEVELOPER_UNAVAILABLE' || code === 'STALE_REVISION') {
        error.value = '개발자의 참여 여부나 공고가 바뀌어 요청을 보내지 못했어요. 최신 공개 프로필과 모집 상태를 확인해 주세요.'
      } else if (code === 'APPLICATION_EXISTS') {
        error.value = '이 개발자가 이미 지원했어요. 지원서를 확인해 주세요.'
      } else {
        error.value = '요청을 처리하지 못했어요. 공고 상태를 새로고침한 뒤 다시 시도해 주세요.'
      }
    } finally {
      busy.value = false
      if (refreshQueued && !disposed) {
        refreshQueued = false
        void recheck()
      }
    }
  }
  function refresh() {
    return run(async () => {
      if (!/^[1-9][0-9]{0,18}$/.test(id)) {
        error.value = '공고 번호를 확인해 주세요.'
        return
      }
      const value = await getRecommendation(id)
      if (!posting.value) {
        const current = await request<Posting>('/postings/' + encodeURIComponent(id))
        posting.value = current
        if (canManage.value) {
          const [settings, invitations] = await Promise.all([getRecommendationPolicy(),
            allPages<SupportRequest>('/members/me/support-invitations?' + new URLSearchParams({ box: 'SENT', postingId: id }))])
          policy.value = settings
          sent.value = invitations.filter(row => row.postingId === id)
        }
      }
      track(value)
    })
  }
  async function recheck() {
    if (busy.value) { refreshQueued = true; return }
    if (!posting.value || disposed || pending.value) return
    const manual = openedLookup()
    checking.value = true
    manualProfile.value = undefined
    try {
      await refresh()
      if (error.value) clearPage()
      else if (manual && !disposed) await findDeveloper(manual)
    } finally {
      checking.value = false
    }
  }
  // Keep the active form, search and scroll position when the permissions
  // have not changed. A newer foreground action always owns its own result.
  let validating = false
  async function revalidateVisible() {
    if (disposed || validating || busy.value || checking.value || !posting.value) return
    const epoch = visibilityEpoch
    const previous = result.value
    const lookup = manualProfile.value
    const candidates = !pending.value && previous?.developers.length
    if (!lookup && !candidates) return
    validating = true
    try {
      const [next, person] = await Promise.all([
        candidates ? getRecommendation(id) : undefined,
        lookup ? developerProfile(lookup.memberId).catch(cause => {
          if (cause instanceof ApiError && cause.status === 404) return null
          throw cause
        }) : undefined,
      ])
      if (epoch !== visibilityEpoch || disposed || busy.value || checking.value) return
      if (next && result.value === previous) {
        track(next)
        if (pending.value) {
          clearTimeout(timer)
          timer = setTimeout(refresh, 2500)
        }
      }
      if (lookup && manualProfile.value === lookup) {
        manualProfile.value = person?.memberId === lookup.memberId ? person : null
      }
    } catch {
      if (disposed || busy.value || checking.value || result.value !== previous || manualProfile.value !== lookup) return
      clearPage()
      error.value = '공개 상태를 확인하지 못했어요. 새로고침해 주세요.'
    } finally {
      validating = false
    }
  }
  watchPublicVersions(
    () => [...(result.value?.developers.map(row => row.memberId) ?? []), openedLookup()].filter(Boolean),
    visible => {
      const lookup = openedLookup()
      const withdrawn = result.value?.developers.some(row => !visible.has(row.memberId))
      if (withdrawn && result.value) {
        visibilityEpoch++
        // Do not keep a withdrawn card or its invitation form while the GET is pending.
        result.value = { ...result.value, developers: [] }
        void recheck()
      }
      if (!lookup) return
      if (!visible.has(lookup)) {
        visibilityEpoch++
        manualProfile.value = null
      } else if (!busy.value && !checking.value && visible.get(lookup) !== manualProfile.value?.rowVersion) {
        void findDeveloper(lookup)
      }
    },
  )
  onProfileReturn(recheck, revalidateVisible)
  function reload() {
    if (busy.value) return
    clearPage()
    consent.value = false
    return refresh()
  }
  function start() {
    const current = posting.value
    const version = policy.value?.version
    if (!current || !version || !consent.value || !canManage.value || !isOpenForRecruitment(current) || pending.value) return
    return run(async () => {
      await startRecommendation(id, current.rowVersion, version, keyFor(['start', current.rowVersion, version]))
      attempt = undefined
      consent.value = false
      notice.value = ''
      // Clear prior candidates until the server reports the new run.
      track({ job: null, developers: [], eligibleCandidateCount: 0, consideredCandidateCount: 0, coverageLimited: false })
      pending.value = true
    })
  }
  function revoke() {
    const job = result.value?.job
    if (!job) return
    return run(async () => {
      await revokeRecommendation(job.aiRunId, keyFor(['revoke', job.aiRunId]))
      attempt = undefined
      consent.value = false
      result.value = undefined
      track(await getRecommendation(id))
      notice.value = '이번 추천의 동의를 철회했어요.'
    })
  }
  function findDeveloper(memberId: string) {
    return run(async () => {
      manualProfile.value = undefined
      if (lastPublicLookup !== memberId) lastPublicLookup = ''
      try {
        const person = await developerProfile(memberId)
        manualProfile.value = person?.memberId === memberId ? person : null
        if (manualProfile.value) lastPublicLookup = memberId
      } catch (cause) {
        if (!(cause instanceof ApiError && cause.status === 404)) throw cause
        manualProfile.value = null
      }
    })
  }
  function invite(memberId: string, message: string, responseHours: number | '', manual = false) {
    if (typeof responseHours !== 'number' || !Number.isInteger(responseHours) || responseHours < 1 || responseHours > 8760) return
    const current = posting.value
    const job = result.value?.job
    if (!current || !canManage.value || hasSent(memberId)) return
    let aiRunId: string | null = null
    if (manual) {
      if (manualProfile.value?.memberId !== memberId || !manualProfile.value.availableForNewWork) return
    } else {
      const candidate = result.value?.developers.find(row => row.memberId === memberId)
      if (job?.status !== 'SUCCEEDED' || !candidate || !canRequestCandidate(candidate)) return
      aiRunId = job.aiRunId
    }
    return run(async () => {
      notice.value = ''
      const body = { postingRevisionId: current.postingRevisionId, recipientId: memberId, aiRunId, message, responseHours }
      try {
        const invitation = await sendSupportRequest(id, body, keyFor(body))
        sent.value.unshift(invitation)
        const recommendation = result.value
        if (recommendation && !pending.value) {
          const { invitationId, status } = invitation
          track({
            ...recommendation,
            developers: recommendation.developers.map(row => row.memberId === memberId
              ? { ...row, supportRequest: { invitationId, status } } : row),
          })
        }
        attempt = undefined
        notice.value = '지원 요청을 보냈어요.'
      } catch (cause) {
        if (cause instanceof ApiError && ['DEVELOPER_UNAVAILABLE', 'STALE_REVISION'].includes(cause.code)) {
          attempt = undefined
          manualProfile.value = undefined
          result.value = undefined
          track(await getRecommendation(id))
        } else if (cause instanceof ApiError && ['INVITATION_ALREADY_PENDING', 'APPLICATION_EXISTS'].includes(cause.code)) {
          attempt = undefined
          track(await getRecommendation(id))
        }
        throw cause
      }
    })
  }

  onMounted(refresh)
  onUnmounted(() => { disposed = true; clearTimeout(timer) })
  return { posting, result, checking, policy, consent, canManage, busy, pending, error, notice, hasSent, reload, start, revoke, manualProfile, findDeveloper, invite }
}

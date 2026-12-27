import { computed, onMounted, onUnmounted, ref } from 'vue'
import { useAuthStore } from '../auth-store'
import type { Policy } from '../change-api'
import { canStartTrade, isOpenForRecruitment } from '../access'
import type { Posting } from '../recruitment'
import { ApiError, request } from '../session-api-client'
import {
  canRequestCandidate, getRecommendation, getRecommendationPolicy, sendSupportRequest, startRecommendation, validResponseHours,
  type Candidate, type Recommendation,
} from './matching-api'

export function useRecommendations(id: string) {
  const auth = useAuthStore()
  const posting = ref<Posting>()
  const result = ref<Recommendation>()
  const policy = ref<Policy>()
  const consent = ref(false)
  const busy = ref(false)
  const pending = ref(false)
  const error = ref('')
  const notice = ref('')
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
      } else if (code === 'AI_ALREADY_RUNNING') {
        pending.value = true
        if (!disposed) timer = setTimeout(refresh, 1000)
      } else if (code === 'RATE_LIMITED') {
        error.value = '오늘의 추천 요청 한도에 도달했어요.'
      } else if (code === 'INVITATION_ALREADY_PENDING') {
        error.value = '이 개발자에게 보낸 지원 요청이 이미 응답 대기 중이에요.'
      } else if (code === 'APPLICATION_EXISTS') {
        error.value = '이 개발자가 이미 지원했어요. 지원서를 확인해 주세요.'
      } else {
        error.value = '요청을 처리하지 못했어요. 공고 상태를 새로고침한 뒤 다시 시도해 주세요.'
      }
    } finally {
      busy.value = false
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
        if (canManage.value) policy.value = await getRecommendationPolicy()
      }
      track(value)
    })
  }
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
  function invite(candidate: Candidate, message: string, responseHours: number) {
    const current = posting.value
    const recommendation = result.value
    const job = recommendation?.job
    if (!current || !recommendation || job?.status !== 'SUCCEEDED' || !canManage.value || !canRequestCandidate(candidate) || !validResponseHours(responseHours)) return
    return run(async () => {
      const body = { postingRevisionId: current.postingRevisionId, recipientId: candidate.memberId, aiRunId: job.aiRunId, message, responseHours }
      try {
        const { invitationId, status } = await sendSupportRequest(id, body, keyFor(body))
        track({
          ...recommendation,
          developers: recommendation.developers.map(row => row.memberId === candidate.memberId
            ? { ...row, supportRequest: { invitationId, status } } : row),
        })
      } catch (cause) {
        if (cause instanceof ApiError && ['INVITATION_ALREADY_PENDING', 'APPLICATION_EXISTS'].includes(cause.code)) {
          attempt = undefined
          track(await getRecommendation(id))
        }
        throw cause
      }
      attempt = undefined
      notice.value = candidate.nickname + ' 님에게 지원 요청을 보냈어요.'
    })
  }

  onMounted(refresh)
  onUnmounted(() => { disposed = true; clearTimeout(timer) })
  return { posting, result, policy, consent, canManage, busy, pending, error, notice, reload, start, invite }
}

<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, watchEffect } from 'vue'
import { Sparkles, FileText, MessageCircle, RefreshCw } from 'lucide-vue-next'
import { api, currentAgreement, getPolicy, readAnalysis, startAnalysis } from './change-api'
import type { Agreement, ChangeRequest, Job, Policy } from './change-api'
import { errorMessage } from './policy-api'

const props = defineProps<{ request: ChangeRequest; agreement: Agreement; canStart: boolean; client: boolean; canReview: boolean }>()
const emit = defineEmits<{ result: [job: Job | null]; review: [] }>()
const policy = ref<Policy | null>(null)
const job = ref<Job | null>(null)
const basisCurrent = ref(props.request.basisCurrent)
const consent = ref(false)
const busy = ref(false)
const error = ref('')
const info = ref('')
const pending = new AbortController()
let analysisKey: string | undefined
onUnmounted(() => pending.abort())
const conclusions = {
  IN_SCOPE_CORRECTION_CANDIDATE: { label: '기존 범위 보완 후보', detail: '이미 계약에 포함된 작업인지 양측이 확인해 주세요.', tone: 'correction' },
  CONTRACT_CHANGE_CANDIDATE: { label: '계약 변경 후보', detail: '변경 범위와 추가 금액·일정을 협의해 주세요.', tone: 'change' },
  NEEDS_CLARIFICATION: { label: '추가 확인 필요', detail: '아래 확인 질문을 검토한 후 요청 유형을 결정해 주세요.', tone: 'question' },
} as const
const conclusion = computed(() => job.value?.result ? conclusions[job.value.result.classification_candidate] : undefined)
const relatedItems = computed(() => props.agreement.contract.items.filter(item => job.value?.result?.related_requirement_ids?.includes(String(item.requirementId))))
watchEffect(() => emit('result', basisCurrent.value && job.value?.status === 'SUCCEEDED' && !busy.value ? job.value : null))
const staleNote = computed(() => ({
  IN_PROGRESS: '이 변경 요청은 확정 계약에 반영됐어요.',
  DONE: '처리가 완료된 요청이에요.',
  CANCELED: '취소된 요청이에요.',
}[props.request.status] ?? '기준 계약이나 요청 상태가 바뀌었어요. 현재 계약으로 다시 협의해 주세요.'))
const running = computed(() => job.value?.status === 'PENDING' || job.value?.status === 'RUNNING')
const citations = computed(() => {
  const contract = props.agreement.contract
  const prefix = 'agreement-' + props.agreement.revisionId
  return (job.value?.result?.source_ids ?? []).map(id => {
    const item = contract.items.find(row => id === prefix + '-requirement-' + row.requirementId)
    if (item) return { id, title: item.title ?? item.name ?? '작업 범위', text: item.description }
    const criterion = contract.criteria.find(row => id === prefix + '-criterion-' + row.id)
    if (criterion) {
      const related = contract.items.find(row => row.requirementId === criterion.requirementId)
      return { id, title: (related?.title ?? related?.name ?? '계약 항목') + ' 검수 기준', text: criterion.expectedResult }
    }
    return { id, title: '계약 근거 식별자', text: '' }
  })
})

async function run(action: () => Promise<void>) {
  if (busy.value || pending.signal.aborted) return
  busy.value = true
  error.value = info.value = ''
  try { await action() }
  catch (cause) { if (!pending.signal.aborted) error.value = errorMessage(cause) }
  finally { if (!pending.signal.aborted) busy.value = false }
}

async function verifyResult(result: Job) {
  if (result.status === 'SUCCEEDED') {
    const current = await currentAgreement(props.agreement.workspaceId)
    if (current.snapshotHash !== props.agreement.snapshotHash) {
      basisCurrent.value = false
      job.value = { ...result, status: 'STALE', result: null }
      return
    }
  }
  if (!pending.signal.aborted) job.value = result
}

async function poll(id: string) {
  for (let attempt = 0; attempt < 112 && !pending.signal.aborted; attempt++) {
    const result = await readAnalysis(id, pending.signal)
    if (pending.signal.aborted) return
    await verifyResult(result)
    if (!running.value) return
    await new Promise(resolve => setTimeout(resolve, 800))
  }
  if (!pending.signal.aborted && running.value) info.value = '분석이 진행 중이에요. 최신 결과를 다시 확인할 수 있어요.'
}

function load() {
  return run(async () => {
    const result = await api<{ workRequestId: string; requestVersion: number; baseRevisionId: string; job: Job | null; basisCurrent: boolean }>(
      '/work-requests/' + encodeURIComponent(props.request.workRequestId) + '/analyses', { signal: pending.signal })
    if (pending.signal.aborted) return
    basisCurrent.value = result.basisCurrent && result.workRequestId === props.request.workRequestId &&
      result.requestVersion === props.request.rowVersion && result.baseRevisionId === props.agreement.revisionId
    job.value = basisCurrent.value ? result.job : null
    if (props.canStart && basisCurrent.value && !policy.value) policy.value = await getPolicy().catch(() => null)
    if (job.value && running.value) await poll(job.value.aiRunId)
  })
}
function analyze() {
  return run(async () => {
    if (!props.canStart || !basisCurrent.value || !policy.value || !consent.value) return
    if (running.value && job.value) return poll(job.value.aiRunId)
    if (job.value?.status === 'FAILED' || job.value?.status === 'STALE') analysisKey = undefined
    analysisKey ??= crypto.randomUUID()
    const started = await startAnalysis(props.request, policy.value.version, analysisKey)
    if (pending.signal.aborted) return
    job.value = started
    await poll(started.aiRunId)
  })
}
onMounted(load)
</script>

<template>
  <section class="ai-feedback fields" aria-label="AI 변경 검토">
    <header class="feedback-head">
      <span class="feedback-icon"><Sparkles :size="21" aria-hidden="true" /></span>
      <div><h3>AI 변경 검토</h3><p>현재 확정 계약과 요청 내용을 비교해 협의할 부분을 짚어 줘요.</p></div>
      <span v-if="job?.status === 'SUCCEEDED' && basisCurrent" class="badge" data-state="COMPLETE">분석 완료</span>
      <span v-else-if="running" class="badge" data-state="PENDING">분석 중</span>
    </header>
    <p v-if="error" class="error" role="alert">{{ error }}</p>
    <p v-if="info" class="muted" role="status">{{ info }}</p>
    <p v-if="busy && !job" class="muted" role="status">AI 검토를 확인하고 있어요.</p>
    <p v-else-if="!basisCurrent" class="muted">{{ staleNote }}</p>
    <template v-else>
      <div v-if="job?.status === 'SUCCEEDED' && conclusion && job.result" class="feedback-results fields">
        <div class="conclusion" :data-tone="conclusion.tone">
          <small>AI 검토 의견</small><h4>{{ conclusion.label }}</h4><p>{{ job.result.explanation }}</p>
          <p class="feedback-next">{{ conclusion.detail }}</p>
          <p class="feedback-note">AI 의견은 실제 계약 범위와 다를 수 있어요. 아래에 인용된 조건이 이번 요청과 일치하는지 확인해 주세요.</p>
        </div>
        <div v-if="relatedItems.length" class="feedback-card">
          <h4>AI가 연결한 계약 항목</h4>
          <ul><li v-for="item in relatedItems" :key="item.requirementId"><strong>{{ item.title ?? item.name }}</strong> <span class="badge">{{ item.scopeType === 'INCLUDED' ? '계약 포함' : item.scopeType === 'EXCLUDED' ? '계약 제외' : '미확정' }}</span><p class="preserve">{{ item.description }}</p></li></ul>
        </div>
        <div v-if="citations.length" class="feedback-card">
          <h4><FileText :size="17" aria-hidden="true" /> 판단 근거 · 확정 계약 v{{ agreement.versionNo }}</h4>
          <ul aria-label="현행 계약 근거"><li v-for="item in citations" :key="item.id">
            <strong>{{ item.title }}</strong><p v-if="item.text" class="preserve">{{ item.text }}</p>
            <details><summary>근거 식별자</summary><code>{{ item.id }}</code></details>
          </li></ul>
        </div>
        <div v-if="job.result.questions.length" class="feedback-card">
          <h4><MessageCircle :size="17" aria-hidden="true" /> 양측이 확인할 질문</h4>
          <ol aria-label="확인 질문"><li v-for="(question,index) in job.result.questions" :key="index">{{ question }}</li></ol>
        </div>
        <p class="feedback-note">기존 계약 항목의 오류인지, 합의한 범위에 없던 작업인지 양측이 확인하고 요청 유형을 결정해 주세요.</p>
        <button v-if="canReview" class="primary" type="button" @click="emit('review')">요청 유형 직접 확인하기</button>
      </div>
      <p v-else-if="running" role="status">계약 기준과 요청의 차이를 검토하고 있어요.</p>
      <p v-else-if="job?.status === 'FAILED'">AI 검토를 완료하지 못했어요. 요청은 등록되어 있으며 수동으로 협의할 수 있습니다.</p>
      <p v-else-if="job?.status === 'STALE'">이전 AI 검토의 계약 기준이 바뀌었어요. 최신 요청에서 다시 확인해 주세요.</p>
      <template v-else-if="!busy && !job"><p>{{ client ? 'AI로 확인할 내용을 정리한 뒤 개발자와 변경 범위를 협의해 보세요.' : '의뢰인이 AI 검토를 요청하면 이곳에서 의견과 계약 근거를 함께 볼 수 있어요.' }}</p></template>
      <div v-if="canStart && !running && job?.status !== 'SUCCEEDED' && policy" class="fields feedback-actions">
        <details><summary>AI 이용 안내</summary><p>{{ policy.content }}</p></details>
        <label class="feedback-consent"><input v-model="consent" type="checkbox" :disabled="busy"> 이 요청의 AI 검토에 동의합니다.</label>
        <button type="button" class="primary" :disabled="busy || !consent" @click="analyze"><Sparkles :size="16" aria-hidden="true" /> {{ job?.status === 'FAILED' ? '분석 재시도' : 'AI 분석 요청' }}</button>
      </div>
      <p v-else-if="canStart && !policy && !busy && job?.status !== 'SUCCEEDED' && !running" class="muted">AI 이용 안내를 불러오지 못했어요. 다시 조회하거나 직접 협의해 주세요.</p>
    </template>
    <button v-if="!busy" type="button" class="text-link feedback-refresh" @click="load"><RefreshCw :size="14" aria-hidden="true" /> AI 검토 최신 결과 확인</button>
  </section>
</template>

<style scoped>
.ai-feedback { min-width: 0; background: var(--paper); border: 1px solid var(--border); border-radius: 13px; padding: clamp(14px, 2.4vw, 20px); overflow-wrap: anywhere; }
.feedback-head { display: flex; align-items: flex-start; gap: 12px; flex-wrap: wrap; }
.feedback-head > div { flex: 1; min-width: min(100%, 150px); }
.feedback-icon { display: grid; place-items: center; width: 42px; height: 42px; border-radius: 10px; background: var(--accent-soft); color: var(--accent); flex-shrink: 0; }
h3,h4,p,ul,ol { margin: 0; }
.feedback-head p, .feedback-note { color: var(--muted); font-size: 13px; }
.feedback-results { gap: 10px; }
.conclusion { display: grid; gap: 7px; border-left: 4px solid var(--accent); background: var(--accent-soft); border-radius: 9px; padding: 14px; }
.conclusion[data-tone="correction"] { background: var(--green-soft); border-color: var(--green-text); }
.conclusion[data-tone="question"] { background: var(--yellow-soft); border-color: var(--yellow-text); }
.conclusion small { font-weight: 650; }
.conclusion h4 { font-size: 20px; }
.feedback-next { font-weight: 650; }
.feedback-card { display: grid; gap: 9px; background: var(--soft); border-radius: 9px; padding: 12px; }
.feedback-card h4 { display: flex; align-items: center; gap: 7px; font-size: 15px; }
.feedback-card ul, .feedback-card ol { padding-left: 1.25rem; display: grid; gap: 8px; }
.feedback-card li p { margin-top: 3px; }
.feedback-card details { font-size: 12px; color: var(--muted); margin-top: 4px; }
.feedback-consent { display: flex; align-items: center; gap: 8px; }
.feedback-actions button, .feedback-refresh { display: inline-flex; align-items: center; gap: 6px; justify-self: start; }
</style>

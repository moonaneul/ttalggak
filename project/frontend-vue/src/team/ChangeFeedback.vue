<script setup lang="ts">
import { displayText } from "./display-label"
import RefreshAction from "./RefreshAction.vue"
import { linkedParts } from './change-parts'
import DataNotice from "./DataNotice.vue"
import HelpTip from "./HelpTip.vue"
import { computed, onMounted, onUnmounted, ref, watchEffect } from 'vue'
import { Sparkles, FileText, MessageCircle } from 'lucide-vue-next'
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
  IN_SCOPE_CORRECTION_CANDIDATE: { label: '약속한 기능을 고쳐야 할 수 있어요', detail: '계약서에 적힌 동작과 실제 화면을 비교해 보세요.', tone: 'correction' },
  CONTRACT_CHANGE_CANDIDATE: { label: '계약을 변경해야 할 수 있어요', detail: '추가 비용이 드는지, 납품일이 달라지는지 개발자와 먼저 확인해 주세요.', tone: 'change' },
  NEEDS_CLARIFICATION: { label: '추가 확인 필요', detail: '원하는 결과와 현재 화면에서 다른 점을 적어 주세요.', tone: 'question' },
} as const
const conclusion = computed(() => job.value?.result ? conclusions[job.value.result.classification_candidate] : undefined)
const parts = computed(() => linkedParts(props.request.description, props.agreement, [
  ...props.request.targetRequirementIds, ...(job.value?.result?.related_requirement_ids ?? []),
]))
const relatedItems = computed(() => props.agreement.contract.items.filter(item =>
  !parts.value.some(row => row.items.some(part => part.requirementId === item.requirementId)) &&
  job.value?.result?.related_requirement_ids?.includes(String(item.requirementId))
  && !citations.value.some(entry => entry.id === 'agreement-' + props.agreement.revisionId + '-requirement-' + item.requirementId)))
watchEffect(() => emit('result', basisCurrent.value && job.value?.status === 'SUCCEEDED' && !busy.value ? job.value : null))
const staleNote = computed(() => ({
  IN_PROGRESS: '이 변경 요청은 확정 계약에 반영됐어요.',
  DONE: '이미 처리한 요청이에요.',
  CANCELED: '취소된 요청이에요.',
}[props.request.status] ?? '계약이나 요청 상태가 바뀌었어요. 현재 계약을 기준으로 다시 논의해 주세요.'))
const running = computed(() => job.value?.status === 'PENDING' || job.value?.status === 'RUNNING')
const listedInParts = (id: string) => parts.value.some(row => row.items.some(item =>
  id === 'agreement-' + props.agreement.revisionId + '-requirement-' + item.requirementId))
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
    return undefined
  }).filter(row => row !== undefined)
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
  if (!pending.signal.aborted && running.value) info.value = '아직 분석 중이에요. 잠시 후 결과를 확인해 주세요.'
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
    // A completed analysis is a new user command. Reuse the key only while
    // recovering an uncertain submission or polling the same running job.
    if (job.value && !running.value) analysisKey = undefined
    analysisKey ??= crypto.randomUUID()
    const started = await startAnalysis(props.request, policy.value.version, analysisKey)
    if (pending.signal.aborted) return
    job.value = started
    consent.value = false
    await poll(started.aiRunId)
  })
}
onMounted(load)
</script>

<template>
  <section class="ai-feedback fields" aria-label="AI 변경 검토">
    <header class="feedback-head">
      <span class="feedback-icon"><Sparkles :size="21" aria-hidden="true" /></span>
      <div><h3><HelpTip label="AI 검토"><template #anchor>AI 변경 검토</template>AI가 계약과 요청을 비교한 결과예요. 참고만 하시고 요청 유형은 계약서를 보고 직접 정해 주세요.</HelpTip></h3></div>
      <RefreshAction v-if="!busy" label="검토 결과 새로고침" @reload="load" />
      <span v-if="running" class="badge" data-state="PENDING">분석 중</span>
    </header>
    <p v-if="error" class="error" role="alert">{{ error }}</p>
    <p v-if="info" class="muted" role="status">{{ info }}</p>
    <p v-if="busy && !job" class="muted" role="status">AI 검토 결과를 불러오는 중…</p>
    <p v-else-if="!basisCurrent" class="muted">{{ staleNote }}</p>
    <template v-else>
      <div v-if="job?.status === 'SUCCEEDED' && conclusion && job.result" class="feedback-results fields">
        <div class="conclusion" :data-tone="conclusion.tone">
          <h4><HelpTip label="검토 결과"><template #anchor>{{ conclusion.label }}</template>AI 의견만으로 계약이나 비용이 바뀌지 않아요.</HelpTip></h4><p class="preserve">{{ displayText(job.result.explanation) }}</p>
          <p class="feedback-next">{{ conclusion.detail }}</p>
        </div>
        <section v-if="parts.length" class="feedback-card parts">
          <h4><HelpTip label="요청별 근거"><template #anchor>요청과 계약 내용 비교</template>연결된 계약 항목 중 요청에 이름이 나온 항목만 표시해요. AI 의견은 요청 전체에 대한 분석이에요.</HelpTip></h4>
          <div v-for="(row,index) in parts" :key="index" class="part">
            <div><small>의뢰인 요청</small><strong>{{ row.part }}</strong></div>
            <div>
              <small>{{ agreement.versionNo }}차 계약</small>
              <div v-for="item in row.items" :key="item.requirementId">
                <strong>{{ displayText(item.title ?? item.name) }}</strong> · {{ item.scopeType === 'INCLUDED' ? '포함' : item.scopeType === 'EXCLUDED' ? '제외' : '미확정' }}
                <p class="preserve">{{ displayText(item.description) }}</p>
              </div>
              <strong v-if="!row.items.length" class="verify-scope">이 요청과 바로 연결되는 항목을 찾지 못했어요. 계약서 원문도 확인해 주세요.</strong>
            </div>
          </div>
        </section>
        <div v-if="relatedItems.length" class="feedback-card">
          <h4>관련된 계약 내용</h4>
          <ul><li v-for="item in relatedItems" :key="item.requirementId"><strong>{{ displayText(item.title ?? item.name) }}</strong> <span class="badge">{{ item.scopeType === 'INCLUDED' ? '계약 포함' : item.scopeType === 'EXCLUDED' ? '계약 제외' : '미확정' }}</span><p class="preserve">{{ displayText(item.description) }}</p></li></ul>
        </div>
        <div v-if="citations.some(c => !listedInParts(c.id))" class="feedback-card">
          <h4><FileText :size="17" aria-hidden="true" /> 판단 근거 · {{ agreement.versionNo }}차 계약</h4>
          <ul aria-label="현행 계약 근거"><li v-for="item in citations.filter(c => !listedInParts(c.id))" :key="item.id">
            <strong>{{ displayText(item.title) }}</strong><p v-if="item.text" class="preserve">{{ item.text }}</p>

          </li></ul>
        </div>
        <div v-if="job.result.questions.length" class="feedback-card">
          <h4><MessageCircle :size="17" aria-hidden="true" /> 함께 정할 내용</h4>
          <p v-if="job.result.questions.length === 1" aria-label="확인 질문">{{ job.result.questions[0] }}</p>
          <ol v-else aria-label="확인 질문"><li v-for="(question,index) in job.result.questions" :key="index">{{ question }}</li></ol>
        </div>
        <button v-if="canReview" class="primary" type="button" @click="emit('review')">요청 유형 직접 확인하기</button>
      </div>
      <p v-else-if="running" role="status">{{ job?.status === 'PENDING' ? '변경 검토 대기 중…' : '계약과 변경 요청 비교 중…' }} 검토 후 함께 정할 내용을 보여 드려요.</p>
      <p v-else-if="job?.status === 'FAILED'">AI 검토를 마치지 못했어요. 요청은 등록했으니 상대방과 직접 논의할 수 있어요.</p>
      <p v-else-if="job?.status === 'STALE'">검토 후 계약이 바뀌었어요. 최신 요청을 확인하세요.</p>
      <span v-else-if="!busy && !job && !client" class="badge">검토 요청 전</span>
      <div v-if="canStart && !running && policy" class="fields feedback-actions">
        <DataNotice title="AI 이용 안내">{{ policy.content }}</DataNotice>
        <label class="feedback-consent"><input v-model="consent" type="checkbox" :disabled="busy"> 이 요청의 AI 검토에 동의합니다.</label>
        <button type="button" class="primary" :disabled="busy || !consent" @click="analyze"><Sparkles :size="16" aria-hidden="true" /> {{ job?.status === 'FAILED' ? '분석 재시도' : job?.status === 'SUCCEEDED' ? '다시 분석 요청' : 'AI 분석 요청' }}</button>
      </div>
      <p v-else-if="canStart && !policy && !busy && job?.status !== 'SUCCEEDED' && !running" class="muted">AI 안내를 불러오지 못했어요. 다시 시도해 주세요.</p>
    </template>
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
.conclusion h4 { font-size: 18px; line-height: 1.45; }
.conclusion p { word-break: keep-all; overflow-wrap: anywhere; }
.feedback-next { font-weight: 650; }
.feedback-card { display: grid; gap: 9px; background: var(--soft); border-radius: 9px; padding: 12px; }
.feedback-card h4 { display: flex; align-items: center; gap: 7px; font-size: 15px; }
.feedback-card ul, .feedback-card ol { padding-left: 1.25rem; display: grid; gap: 8px; }
.feedback-card li p { margin-top: 3px; }
.feedback-card details { font-size: 12px; color: var(--muted); margin-top: 4px; }
.feedback-consent { display: flex; align-items: center; gap: 8px; }
.feedback-actions button, .feedback-refresh { display: inline-flex; align-items: center; gap: 6px; justify-self: start; }
.team-app .ai-feedback .feedback-results { gap:24px; }
.team-app .ai-feedback .feedback-card { background:transparent; padding:0; border:0; }
.team-app .ai-feedback .conclusion { padding:18px 20px; background:#edf3fb; color:var(--ink); border:0; line-height:1.7; }
.team-app .ai-feedback .part { display:grid; grid-template-columns:2fr 3fr; gap:14px 28px; padding:18px 0; line-height:1.65; border-bottom:1px solid var(--border); }
.part > div { min-width:0; overflow-wrap:anywhere; }
.part small { display:block; margin-bottom:6px; color:var(--muted); font-size:13px; }
.part .verify-scope { color:#934e11; }
.team-app .ai-feedback .part p { color:var(--muted); margin:6px 0 0; }
@media(max-width:640px){.team-app .ai-feedback .part { grid-template-columns:1fr; }}
</style>

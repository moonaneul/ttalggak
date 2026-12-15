<script setup lang="ts">
import { Sparkles } from 'lucide-vue-next'
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { api, ApiError, post, write } from './change-api'
import type { Job, Policy } from './change-api'
import type { IntakeDraft, RequestItem } from './intake-api'

type Result = {
  suggested_items: { item_id: string; title: string; text: string; state: RequestItem['state']; source_ids: string[] }[]
  unresolved_topics?: string[]
  questions: { question_id: string; question: string; reason: string }[]
}
const props = defineProps<{ draft: IntakeDraft }>()
const emit = defineEmits<{ updated: [id: string]; working: [value: boolean] }>()
const base = '/drafts/' + props.draft.draftId
const policy = ref<Policy>()
const consent = ref(false)
const job = ref<Job<Result>>()
const answers = ref<Record<string,string>>({})
const picks = ref<string[]>([])
const audience = ref<Record<string,RequestItem['audience']>>({})
const busy = ref(false)
const message = ref('')
const failure = computed(() => ({
  MODEL_NOT_CONFIGURED: 'AI 상담을 준비하고 있어요. 저장한 초안에서 잠시 후 다시 상담하거나 직접 작성하세요.',
  AI_SERVICE_NOT_CONFIGURED: '지금은 상담을 시작할 수 없어요. 초안은 저장돼 있어요.',
  MODEL_TIMEOUT: '상담 응답 시간이 지났어요. 저장한 초안으로 다시 시도하거나 직접 작성할 수 있어요.',
  MODEL_UNAVAILABLE: '지금 AI 상담을 연결할 수 없어요. 저장한 초안은 직접 편집할 수 있어요.',
  AI_OUTPUT_INVALID: '상담 결과를 확인하지 못했어요. 저장한 초안에는 반영하지 않았어요.',
} as Record<string, string>)[job.value?.error?.code ?? ''])
const waiting = computed(() => job.value?.status === 'PENDING' || job.value?.status === 'RUNNING')
const controller = new AbortController()
const states = { KNOWN: '정해짐', EXCLUDED: '제외', UNDECIDED: '미정' }
let attempt: { signature: string; key: string } | undefined
function key(action: string, body: object) {
  const signature = JSON.stringify([action,body])
  if (attempt?.signature !== signature) attempt = { signature, key: crypto.randomUUID() }
  return attempt.key
}
async function run(work: () => Promise<void>) {
  if (busy.value) return
  busy.value = true
  emit('working', true)
  message.value = ''
  try { await work() }
  catch (e) {
    message.value = e instanceof ApiError && e.code === 'STALE_REVISION'
      ? '의뢰가 변경됐어요. 저장된 초안을 다시 열어 주세요.'
      : '상담 요청을 처리하지 못했어요. 저장한 의뢰는 직접 편집할 수 있어요.'
  } finally {
    busy.value = false
    emit('working', false)
  }
}
async function refresh(id: string) {
  const latest = await api<Job<Result>>('/ai-runs/' + id, { signal: controller.signal })
  job.value = latest
  if (waiting.value) {
    timer = window.setTimeout(() => run(() => refresh(id)), 1500)
  }
}
let timer: number | undefined
onUnmounted(() => { controller.abort(); window.clearTimeout(timer) })
onMounted(() => run(async () => {
  policy.value = await api<Policy>('/ai-consultation-policy')
  const history = await api<{items: Job<Result>[]}>(base + '/consultations')
  if (history.items.length) await refresh(history.items[0].aiRunId)
}))
function start() {
  if (!consent.value || !policy.value || waiting.value) return
  const body = { expectedVersion: props.draft.rowVersion, allowAiUse: true, consentVersion: policy.value.version }
  return run(async () => {
    const next = await post<Job<Result>>(base + '/consultations', body, key('start',body))
    attempt = undefined
    consent.value = false
    answers.value = {}
    picks.value = []
    job.value = next
    await refresh(next.aiRunId)
  })
}
function save(action: 'answer' | 'apply') {
  const current = job.value
  if (!current?.result || current.status !== 'SUCCEEDED') return
  const items = current.result.questions.map(q => ({
    questionId: q.question_id, answerText: answers.value[q.question_id]?.trim(),
  })).filter(a => a.answerText)
  const selectable = new Set(current.result.suggested_items.filter(item => item.state !== 'EXCLUDED').map(item => item.item_id))
  const selectedItems = picks.value.filter(id => selectable.has(id)).map(itemId => ({ itemId, audience: audience.value[itemId] ?? 'COMMON' }))
  if (action === 'answer' ? !items.length : !selectedItems.length) return
  const body = { expectedDraftVersion: props.draft.rowVersion, aiRunId: current.aiRunId,
    ...(action === 'answer' ? { answers: items } : { selectedItems }) }
  return run(async () => {
    await post(base + (action === 'answer' ? '/consultation-answers' : '/consultation-results/apply'), body, key(action,body))
    emit('updated', props.draft.draftId)
  })
}
function revoke(id: string) {
  return run(async () => {
    window.clearTimeout(timer)
    await write('DELETE', '/ai-runs/' + id + '/consent', undefined, key('revoke',{ id }))
    job.value = undefined
    message.value = '이 상담의 동의를 철회했어요.'
  })
}
</script>

<template>
  <fieldset class="fields consult-panel" :disabled="busy">
    <legend><Sparkles :size="18" aria-hidden="true" />의뢰 상담</legend>
    <details class="original-brief" :open="!!job">
      <summary>내가 저장한 의뢰 원문</summary>
      <p>{{ draft.brief }}</p>
    </details>
    <p>답변을 저장하고 다시 상담하면 현재 의뢰 조건을 반영해요. 공고는 확인 후 직접 등록하세요.</p>
    <p v-if="message" role="status">{{ message }}</p>
    <details v-if="draft.consultationAnswers?.length">
      <summary>저장한 답변 보기</summary>
      <p v-for="a in draft.consultationAnswers" :key="a.questionId">{{ a.questionText }} — {{ a.answerText }}</p>
    </details>
    <p v-if="waiting" role="status">의뢰 내용을 정리하고 있어요. 응답을 기다리는 동안에도 저장한 초안은 남아 있어요.</p>
    <button v-if="waiting && message" class="button" @click="run(() => refresh(job!.aiRunId))">결과 다시 확인</button>
    <p v-if="job?.status === 'FAILED'" role="alert">{{ failure || '상담 결과를 받지 못했어요. 다시 요청하거나 직접 작성해 주세요.' }}</p>
    <p v-if="job?.status === 'STALE'">이전 결과는 사용할 수 없어요. 현재 초안으로 다시 상담해 주세요.</p>
    <template v-if="job?.status === 'SUCCEEDED' && job.result">
      <p class="muted">긴 의뢰는 일부 문장만 분석할 수 있어요. 원문과 금액·기한·제외 조건을 확인한 뒤 필요한 항목을 선택해 주세요.</p>
      <form v-if="job.result.questions.length" class="fields" @submit.prevent="save('answer')">
        <h3>추가 질문</h3>
        <label v-for="q in job.result.questions" :key="q.question_id">{{ q.question }}
          <small>{{ q.reason }}</small><textarea v-model="answers[q.question_id]" maxlength="2000"></textarea>
        </label>
        <p>답변을 저장하면 지금 제안은 만료돼요. 다시 상담하면 답변을 반영한 제안을 받을 수 있어요.</p>
        <button class="button" :disabled="!Object.values(answers).some(a => a.trim())">답변 저장</button>
      </form>
      <form v-if="job.result.suggested_items.length" class="fields" @submit.prevent="save('apply')">
        <h3>초안에 넣을 항목</h3>
        <p>미정 항목을 선택해도 초안에서 미정으로 남아요.</p>
        <div v-for="item in job.result.suggested_items" :key="item.item_id" class="consult-item" :data-state="item.state">
          <label><input v-model="picks" type="checkbox" :value="item.item_id" :disabled="item.state === 'EXCLUDED'"> {{ item.title }} ({{ states[item.state] }})</label>
          <p>{{ item.text }}</p>
          <details v-if="item.source_ids.length"><summary>근거 출처 {{ item.source_ids.length }}개</summary><p>{{ item.source_ids.join(' · ') }}</p></details>
          <label>이용 대상<select :disabled="item.state === 'EXCLUDED'" :value="audience[item.item_id] ?? 'COMMON'" @change="audience[item.item_id] = ($event.target as HTMLSelectElement).value as RequestItem['audience']">
            <option value="COMMON">공통</option><option value="CUSTOMER">고객</option><option value="OWNER">운영자</option>
          </select></label>
        </div>
        <button class="button primary" :disabled="!picks.length || Object.values(answers).some(a => a.trim())">선택 항목만 초안에 반영</button>
      </form>
      <p v-else>새로 제안된 항목이 없어요. 기존 항목을 확인해 주세요.</p>
    </template>
    <button v-if="job && job.status !== 'STALE'" class="button" @click="revoke(job.aiRunId)">이 상담 동의 철회</button>
    <template v-if="policy && !waiting">
      <p>{{ policy.content }}</p>
      <label><input v-model="consent" type="checkbox"> 저장한 상담 답변을 포함해 이번 AI 상담에 동의합니다.</label>
      <button class="button primary" :disabled="!consent" @click="start">{{ job || draft.consultationAnswers?.length ? '다시 상담하기' : 'AI 상담 시작' }}</button>
    </template>
  </fieldset>
</template>

<style scoped>
.original-brief { background:#fff; border:1px solid var(--line); padding:12px 14px; border-radius:10px; }
.original-brief p { white-space:pre-wrap; overflow-wrap:anywhere; max-height:14rem; overflow:auto; }
.original-brief summary { cursor:pointer; font-weight:700; }
.consult-panel { border: 1px solid var(--border); border-radius: .75rem; padding: 1rem; min-width: 0; }
.consult-panel legend { font-size: 1.1rem; font-weight: 750; }
.consult-item { border-top: 1px solid var(--border); padding: .75rem 0; overflow-wrap: anywhere; }
.consult-item p { margin: .35rem 0; }
.consult-panel { background:#f0f5ff; padding:18px; border-color:#d4e1ff; }
.consult-panel legend { display:flex; align-items:center; gap:7px; padding:0 7px; color:var(--blue-dark); }
.consult-panel form { padding:16px; border:1px solid var(--border); background:white; border-radius:11px; }
.consult-panel form h3 { font-size:17px; }
.consult-panel .consult-item { padding:13px 0 0; }
.consult-panel .consult-item p { margin:8px 0; color:var(--reading); }
.consult-panel .consult-item details { margin-bottom:8px; }
.consult-panel .consult-item[data-state=EXCLUDED] { color:#8f411a; }
.consult-panel [role=alert] { color:#9a212e; }
</style>

<script setup lang="ts">
import { Sparkles } from 'lucide-vue-next'
import { computed, onMounted, onUnmounted, ref, shallowRef, watch } from 'vue'
import RequestText from './RequestText.vue'
import { api, ApiError, post, write } from './change-api'
import type { Job, Policy } from './change-api'
import type { IntakeDraft, RequestItem } from './intake-api'
import { consultationSources, presentSuggestion, presentQuestion, questionReason, requirementLabel, type SourceLines, type Suggestion } from './consultation-items'

type Result = {
  suggested_items: Suggestion[]
  unresolved_topics?: string[]
  questions: { question_id: string; question: string; reason: string }[]
}
const props = defineProps<{ draft: IntakeDraft }>()
const emit = defineEmits<{ updated: [id: string, action: 'answer' | 'apply']; working: [value: boolean]; pending: [value: boolean] }>()
const base = '/drafts/' + props.draft.draftId
const policy = ref<Policy>()
const consent = ref(false)
const job = ref<Job<Result>>()
const answers = ref<Record<string,string>>({})
const answerLimit = 2000
const composing = ref(false)
// Count the original UTF-16 text before trim, matching RequestText and Java's @Size.
const oversized = computed(() => Object.values(answers.value).some(a => a.length > answerLimit))
const picks = ref<string[]>([])
const exclusionPicks = ref(new Set<string>())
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
const sources = shallowRef(new Map<string, SourceLines>())
const cards = computed(() => job.value?.result?.suggested_items.map(item => {
  const card = presentSuggestion(item, sources.value)
  // A new exclusion has its own opt-in. Never overwrite an existing draft decision here.
  const canRecordExclusion = item.state === 'EXCLUDED' && !card.legacy && !card.missing &&
    !props.draft.items.some(row => row.itemId === item.item_id || row.itemKey === item.item_key)
  return { ...card, canRecordExclusion }
}) ?? [])
function toggleExclusion(id: string) {
  if (exclusionPicks.value.has(id)) exclusionPicks.value.delete(id)
  else exclusionPicks.value.add(id)
}
function clearPicks() {
  picks.value = []
  exclusionPicks.value.clear()
}
const questions = computed(() => job.value?.result?.questions.map(q => ({
  ...q, ...presentQuestion(q.question), reason: questionReason(q.reason),
})) ?? [])
const replyOptions: Record<string,string[]> = {
  'q-recommendation_catalog': ['직접 등록한 목록', '제공한 파일', '외부 서비스'],
  'q-recommendation_ambiguity': ['원하는 특징 다시 묻기', '해석별로 추천하기'],
  'q-recommendation_empty': ['결과 없음 안내', '조건 변경 요청'],
}
function shortcuts(id: string, reason: string) {
  const choices = replyOptions[id]
  if (!Array.isArray(choices) || !choices.every(text => reason.includes('‘' + text + '’'))) return []
  return [...choices, '미정']
}
function addSeparator(event: MouseEvent, id: string) {
  const area = (event.currentTarget as HTMLElement).previousElementSibling?.querySelector('textarea')
  const message = answers.value[id]?.trim()
  if (!area || !message || message.length > 48 || /→|->|⇒/u.test(message)) return
  area.setRangeText(message + ' → ', 0, area.value.length, 'end')
  answers.value[id] = area.value
  area.focus()
}
const pendingAnswers = computed(() => composing.value || oversized.value || Object.values(answers.value).some(a => a.trim()))
watch(pendingAnswers, value => emit('pending', value))
function audienceFor(item: Suggestion) {
  return audience.value[item.item_id] ?? props.draft.items.find(i => i.itemId === item.item_id)?.audience ?? 'COMMON'
}
const selectedItems = computed(() => cards.value
  .filter(card => card.canRecordExclusion
    ? exclusionPicks.value.has(card.item.item_id)
    : card.selectable && picks.value.includes(card.item.item_id))
  .map(({ item, term }) => ({
    itemId: item.item_id, audience: term ? 'COMMON' : audienceFor(item),
  })))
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
    const code = e instanceof ApiError ? e.code : ''
    message.value = ({
      STALE_REVISION: '의뢰가 변경됐어요. 저장된 초안을 다시 열어 주세요.',
      VALIDATION_FAILED: '이 상담 내용을 저장할 수 없어요. 입력한 답변을 확인하거나 현재 초안으로 다시 상담해 주세요.',
      AI_INPUT_TOO_LARGE: '의뢰가 너무 길어요. 내용을 나눠서 저장한 뒤 다시 상담해 주세요.',
    } as Record<string, string>)[code] ?? '상담 요청을 처리하지 못했어요. 저장한 의뢰는 직접 편집할 수 있어요.'
  } finally {
    busy.value = false
    emit('working', false)
  }
}
async function refresh(id: string) {
  const latest = await api<Job<Result>>('/ai-runs/' + id, { signal: controller.signal })
  if (latest.aiRunId !== id) throw new Error()
  job.value = latest
  if (waiting.value) {
    timer = window.setTimeout(() => run(() => refresh(id)), 1500)
  }
}
let timer: number | undefined
onUnmounted(() => { controller.abort(); window.clearTimeout(timer) })
onMounted(() => run(async () => {
  sources.value = await consultationSources(props.draft)
  policy.value = await api<Policy>('/ai-consultation-policy')
  const history = await api<{items: Job<Result>[]}>(base + '/consultations')
  if (history.items.length) await refresh(history.items[0].aiRunId)
}))
function start() {
  if (!consent.value || !policy.value || waiting.value || pendingAnswers.value) return
  const body = { expectedVersion: props.draft.rowVersion, allowAiUse: true, consentVersion: policy.value.version }
  return run(async () => {
    const next = await post<Job<Result>>(base + '/consultations', body, key('start',body))
    attempt = undefined
    consent.value = false
    answers.value = {}
    clearPicks()
    audience.value = {}
    job.value = next
    await refresh(next.aiRunId)
  })
}
function save(action: 'answer' | 'apply') {
  const current = job.value
  if (!current?.result || current.status !== 'SUCCEEDED' || composing.value || oversized.value) return
  const items = questions.value.filter(q => q.canAnswer).map(q => ({
    questionId: q.question_id, answerText: answers.value[q.question_id]?.trim(),
  })).filter(a => a.answerText)
  if (action === 'answer' ? !items.length : pendingAnswers.value || !selectedItems.value.length) return
  const body = { expectedDraftVersion: props.draft.rowVersion, aiRunId: current.aiRunId,
    ...(action === 'answer' ? { answers: items } : { selectedItems: selectedItems.value }) }
  return run(async () => {
    await post(base + (action === 'answer' ? '/consultation-answers' : '/consultation-results/apply'), body, key(action,body))
    answers.value = {}
    clearPicks()
    job.value = undefined
    emit('updated', props.draft.draftId, action)
  })
}
function revoke(id: string) {
  return run(async () => {
    window.clearTimeout(timer)
    await write('DELETE', '/ai-runs/' + id + '/consent', undefined, key('revoke',{ id }))
    job.value = undefined
    answers.value = {}
    clearPicks()
    consent.value = false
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
    <p v-if="!job">의뢰 내용을 바탕으로 필요한 기능과 조건을 정리해 드려요. 공고는 직접 확인한 뒤 등록하세요.</p>
    <p v-if="message" role="status">{{ message }}</p>
    <details v-if="draft.consultationAnswers?.length">
      <summary>저장한 답변 보기</summary>
      <dl v-for="a in draft.consultationAnswers" :key="a.aiRunId + ':' + a.questionId" class="consult-history">
        <dt>{{ presentQuestion(a.questionText).label }}</dt><dd>{{ a.answerText }}</dd>
      </dl>
    </details>
    <p v-if="waiting" role="status">의뢰 내용을 정리하고 있어요. 응답을 기다리는 동안에도 저장한 초안은 남아 있어요.</p>
    <button v-if="waiting && message" class="button" @click="run(() => refresh(job!.aiRunId))">결과 다시 확인</button>
    <p v-if="job?.status === 'FAILED'" role="alert">{{ failure || '상담 결과를 받지 못했어요. 다시 요청하거나 직접 작성해 주세요.' }}</p>
    <p v-if="job?.status === 'STALE'">저장한 초안이 바뀌어 이전 결과는 사용할 수 없어요. 필요한 경우 다시 상담해 주세요.</p>
    <template v-if="job?.status === 'SUCCEEDED' && job.result">
      <p class="muted">긴 의뢰는 일부만 분석될 수 있어요. 금액과 기한, 제외할 기능을 원문과 비교해 주세요.</p>
      <form v-if="job.result.questions.length" class="fields" @submit.prevent="save('answer')"
        @compositionstart="composing = true" @compositionend="composing = false" @change="composing = false">
        <h3>추가 질문</h3>
        <template v-for="q in questions" :key="q.question_id">
          <RequestText v-if="q.canAnswer" :label="q.label" :rows="2" :limit="answerLimit" auto-grow
            :model-value="answers[q.question_id] ?? ''" @update:model-value="answers[q.question_id] = $event">
            <small v-if="q.reason">{{ q.reason }}</small>
          </RequestText>
          <p v-else class="reply-warning">{{ q.label }}</p>
          <button v-if="q.canAnswer && q.question_id === 'q-recommendation_match' && q.reason.includes('→')"
            type="button" class="reply-choice" :disabled="!answers[q.question_id]?.trim() ||
              answers[q.question_id].trim().length > 48 || /→|->|⇒/u.test(answers[q.question_id])"
            @click="addSeparator($event, q.question_id)">입력 뒤에 화살표 넣기 →</button>
          <div v-if="q.canAnswer && shortcuts(q.question_id, q.reason).length" class="reply-choices"
            role="group" :aria-label="q.label">
            <button v-for="choice in shortcuts(q.question_id, q.reason)" :key="choice" type="button"
              class="reply-choice" :aria-pressed="answers[q.question_id] === choice"
              :disabled="!!answers[q.question_id]?.trim() && !shortcuts(q.question_id, q.reason).includes(answers[q.question_id])"
              @click="answers[q.question_id] = answers[q.question_id] === choice ? '' : choice">{{ choice }}</button>
          </div>
        </template>
        <template v-if="questions.some(q => q.canAnswer)">
          <p>답변을 저장하면 지금 보이는 제안은 만료돼요. 저장 후 ‘다시 상담하기’를 눌러 새 제안을 받아 주세요.</p>
          <button class="button" :disabled="!pendingAnswers || composing || oversized">답변 저장</button>
        </template>
      </form>
      <form v-if="cards.length" class="fields" @submit.prevent="save('apply')">
        <h3>초안에 넣을 항목</h3>
        <p v-if="cards.some(c => c.legacy)" class="reply-warning">원문이나 짧은 답변만 담긴 항목은 선택할 수 없어요. 다시 상담하거나 직접 의뢰 항목을 작성해 주세요.</p>
        <p v-if="cards.some(c => c.selectable)">필요한 항목을 선택하세요. 미정 항목은 초안에서도 미정으로 남아요.</p>
        <div v-for="{ item, title, text, condition, term, legacy, missing, selectable, canRecordExclusion } in cards" :key="item.item_id"
          class="consult-item" :data-state="item.state" :data-legacy="!!legacy">
          <div class="consult-tags">
            <span v-if="legacy">다시 상담 필요</span>
            <template v-else>
              <span v-if="item.state === 'EXCLUDED'" class="excluded">제외 조건</span>
              <span v-else>{{ condition ? '의뢰 조건' : '요청 기능' }}</span>
              <span v-if="term && title !== requirementLabel(item.item_key, item.kind)">{{ requirementLabel(item.item_key, item.kind) }}</span>
              <span v-if="item.state === 'UNDECIDED'" class="pending">미정</span>
            </template>
          </div>
          <strong v-if="legacy" class="consult-title">{{ title }}</strong>
          <label v-else class="check">
            <input v-model="picks" type="checkbox" :value="item.item_id" :disabled="!selectable">
            <strong class="consult-title">{{ title }}</strong>
          </label>
          <p v-if="text" class="consult-text">{{ text }}</p>
          <p v-if="missing" class="reply-warning">근거 원문을 확인할 수 없어 선택할 수 없어요. 다시 상담해 주세요.</p>
          <details v-if="item.source_ids?.length">
            <summary>근거 보기</summary>
            <div v-for="source in item.source_ids" :key="source" class="consult-evidence">
              <dl v-if="sources.has(source)">
                <template v-for="line in sources.get(source)" :key="line.label">
                  <dt>{{ line.label }}</dt>
                  <dd>{{ line.text }}
                    <details v-if="line.original"><summary>저장 당시 질문 원문</summary>{{ line.original }}</details>
                  </dd>
                </template>
              </dl>
              <p v-else>원문과 연결할 수 없어요. 위에서 저장한 의뢰와 답변을 확인해 주세요.</p>
            </div>
          </details>
          <template v-if="canRecordExclusion">
            <button type="button" class="button record-exclusion" :aria-label="title + ' 제외 조건으로 기록'"
              :aria-pressed="exclusionPicks.has(item.item_id)" @click="toggleExclusion(item.item_id)">
              <span v-if="exclusionPicks.has(item.item_id)" aria-hidden="true">✓</span>
              제외 조건으로 기록
            </button>
            <p class="muted">선택한 뒤 초안에 반영하면 이번 작업에서 뺄 내용으로 남아요.</p>
          </template>
          <label v-if="selectable && !condition" class="audience">이용 대상<select :value="audienceFor(item)" @change="audience[item.item_id] = ($event.target as HTMLSelectElement).value as RequestItem['audience']">
            <option value="COMMON">공통</option><option value="CUSTOMER">고객</option><option value="OWNER">운영자</option>
          </select></label>
        </div>
        <p v-if="cards.some(c => c.term && c.selectable)" class="muted">선택한 예산과 개발 기간은 희망 조건으로만 저장해요. 금액과 완료일은 직접 입력할 수 있어요.</p>
        <template v-if="cards.some(c => c.selectable || c.canRecordExclusion)">
          <p role="status">{{ pendingAnswers ? '작성 중인 답변을 저장하고 다시 상담하거나 입력한 내용을 지워 주세요.' : selectedItems.length + '개 선택' }}</p>
          <button class="button primary" :disabled="!selectedItems.length || pendingAnswers">선택 항목만 초안에 반영</button>
        </template>
      </form>
      <p v-else-if="questions.some(q => q.canAnswer)">새로 제안된 항목이 없어요. 추가 질문에 답하거나 ‘의뢰 항목 추가’로 필요한 기능을 직접 적어 주세요.</p>
      <p v-else>새로 제안된 항목이 없어요. ‘의뢰 항목 추가’로 기능을 직접 적거나, 누가 어떤 일을 할 수 있어야 하는지 의뢰 내용에 적고 저장한 뒤 다시 상담해 주세요.</p>
    </template>
    <button v-if="job && job.status !== 'STALE'" class="button" @click="revoke(job.aiRunId)">이 상담 동의 철회</button>
    <template v-if="policy && !waiting">
      <p>{{ policy.content }}</p>
      <label><input v-model="consent" type="checkbox"> 저장한 상담 답변을 포함해 이번 AI 상담에 동의합니다.</label>
      <button class="button primary" :disabled="!consent || pendingAnswers" @click="start">{{ job || draft.consultationAnswers?.length ? '다시 상담하기' : 'AI 상담 시작' }}</button>
    </template>
  </fieldset>
</template>

<style scoped>
.original-brief { background:#fff; border:1px solid var(--line); padding:12px 14px; border-radius:10px; }
.original-brief p { white-space:pre-wrap; overflow-wrap:anywhere; }
.consult-panel :is(label,small,dt,dd,.consult-title,.consult-text) { white-space:pre-wrap; overflow-wrap:anywhere; word-break:keep-all; }
.original-brief summary { cursor:pointer; font-weight:700; }
.consult-panel { background:#f0f5ff; padding:18px; margin:0; border:1px solid #d4e1ff; border-radius:12px; min-width:0; overflow-wrap:anywhere; }
.consult-panel legend { display:flex; align-items:center; gap:7px; padding:0 7px; color:var(--blue-dark); font-size:1.1rem; font-weight:750; }
.consult-panel form { padding:16px; border:1px solid var(--line); background:white; border-radius:11px; gap:12px; min-width:0; }
.consult-panel :is(h3,p,dl,dd) { margin:0; }
.consult-panel p { color:var(--reading); line-height:1.65; font-size:14px; }
.consult-panel form h3 { font-size:17px; }
.consult-panel summary { font-size:14px; padding:8px 0; font-weight:650; }
.consult-item { border-top:1px solid var(--line); padding:14px 0 0; }
.consult-tags { display:flex; flex-wrap:wrap; gap:6px; margin-bottom:7px; }
.consult-tags span { padding:3px 8px; border-radius:6px; color:#244f9d; background:#eef4ff; font-size:12px; font-weight:700; }
.consult-tags .pending, [data-legacy=true] .consult-tags span { color:#824709; background:#fff2d9; }
.consult-tags .excluded { color:#515f73; background:#edf0f5; }
.consult-title { font-size:16px; line-height:1.55; white-space:pre-wrap; }
.consult-item label.check { align-items:flex-start; flex-direction:row; gap:9px; cursor:pointer; min-height:40px; padding-top:6px; }
.consult-item input[type=checkbox] { margin:3px 0 0; width:18px; height:18px; flex:none; }
.consult-item .consult-text { margin-top:6px; white-space:pre-wrap; }
.consult-item .audience { display:grid; grid-template-columns:auto minmax(0,1fr); align-items:center; gap:14px; margin-top:6px; }
.consult-panel .reply-warning { background:#fff7e7; color:#774307; padding:11px; border-radius:8px; }
.consult-panel :is(.consult-history,.consult-evidence) { background:#f5f8fc; border-radius:9px; padding:12px; margin:5px 0; font-size:14px; }
.consult-panel dt { font-weight:700; color:var(--blue-dark); }
.consult-panel dd { margin-top:4px; white-space:pre-wrap; line-height:1.6; }
.consult-panel dd + dt { margin-top:10px; }
.consult-panel [data-state=EXCLUDED] { color:var(--muted); }
.consult-panel [data-state=EXCLUDED] label.check { cursor:default; }
.consult-panel .record-exclusion { margin-top:8px; min-height:44px; word-break:keep-all; }
.consult-panel .record-exclusion[aria-pressed=true] { background:#eef4ff; border-color:#244f9d; color:#244f9d; }
.consult-panel .button { white-space:normal; }
.consult-panel .reply-choices { display:flex; gap:6px; flex-wrap:wrap; }
.consult-panel .reply-choice { min-height:44px; background:white; border:1px solid #7d8ca4; color:#223961; padding:8px 12px; border-radius:8px; }
.consult-panel .reply-choice[aria-pressed=true] { color:white; background:#244f9d; }
.consult-panel .reply-choice:disabled { color:#5b677f; background:#f2f4f7; }
.consult-panel [role=alert] { color:#9a212e; }
@media (max-width:520px) {
  .consult-panel, .consult-panel form { padding:12px; }
  .consult-panel summary { padding:12px 0; }
}
</style>

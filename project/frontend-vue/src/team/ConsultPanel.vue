<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { Sparkles } from 'lucide-vue-next'
import { api, ApiError, post, write } from './change-api'
import type { Job, Policy } from './change-api'
import type { IntakeDraft, RequestItem } from './intake-api'

type Result = {
  suggested_items: { item_id: string; item_key?: string; title: string; text: string; state: RequestItem['state']; source_ids?: string[] }[]
  excluded_item_keys?: string[]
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
const waiting = computed(() => job.value?.status === 'PENDING' || job.value?.status === 'RUNNING')
const controller = new AbortController()
const states = { KNOWN: '정해짐', EXCLUDED: '제외', UNDECIDED: '미정' }
const excludedTitles = computed(() => [...new Set((job.value?.result?.excluded_item_keys ?? []).map(key =>
  job.value?.result?.suggested_items.find(item => item.item_key === key)?.title
  ?? props.draft.items.find(item => item.itemKey === key)?.title ?? key))])
function sourceLabel(id: string) {
  const prefix = 'draft-' + props.draft.draftId
  const item = props.draft.items.find(row => id === prefix + '-item-' + row.itemId)
  if (item) return item.title
  if (id.startsWith('answer-')) return '저장한 상담 답변'
  return ({ [prefix + '-title']: '의뢰 제목', [prefix + '-brief']: '의뢰 설명', [prefix + '-budget']: '예산 조건', [prefix + '-deadline']: '희망 완료일' } as Record<string,string>)[id] ?? id
}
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
  const selectedItems = picks.value.map(itemId => ({ itemId, audience: audience.value[itemId] ?? 'COMMON' }))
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
  <fieldset class="fields consultation-card" :disabled="busy">
    <legend><Sparkles :size="17" aria-hidden="true" /> AI 의뢰 상담</legend>
    <p class="muted">의뢰 내용을 검토해 예상 작업 범위와 계약 전에 확인할 조건을 제안해요.</p>
    <p v-if="message" role="status">{{ message }}</p>
    <details v-if="draft.consultationAnswers?.length">
      <summary>저장한 답변 보기</summary>
      <p v-for="a in draft.consultationAnswers" :key="a.questionId">{{ a.questionText }} — {{ a.answerText }}</p>
    </details>
    <p v-if="waiting" role="status">의뢰 내용을 정리하고 있어요.</p>
    <button v-if="waiting && message" class="button" @click="run(() => refresh(job!.aiRunId))">결과 다시 확인</button>
    <p v-if="job?.status === 'FAILED'">상담 결과를 받지 못했어요. 다시 요청하거나 직접 작성해 주세요.</p>
    <p v-if="job?.status === 'STALE'">이전 결과는 사용할 수 없어요. 현재 초안으로 다시 상담해 주세요.</p>
    <template v-if="job?.status === 'SUCCEEDED' && job.result">
      <div class="consult-result" aria-label="AI 상담 결과 요약">
        <div><span class="badge" data-state="COMPLETE">분석 완료</span><h3>상담 결과</h3></div>
        <div class="consult-counts"><span>제안 {{ job.result.suggested_items.length }}개</span><span>확인 질문 {{ job.result.questions.length }}개</span><span>제외 {{ excludedTitles.length }}개</span></div>
        <template v-if="excludedTitles.length"><strong>AI가 확인한 제외 범위</strong><ul><li v-for="title in excludedTitles" :key="title">{{ title }}</li></ul></template>
        <template v-if="job.result.unresolved_topics?.length"><strong>추가로 결정할 조건</strong><ul><li v-for="topic in job.result.unresolved_topics" :key="topic">{{ topic }}</li></ul></template>
      </div>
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
        <div v-for="item in job.result.suggested_items" :key="item.item_id">
          <label><input v-model="picks" type="checkbox" :value="item.item_id"> {{ item.title }} ({{ states[item.state] }})</label>
          <p>{{ item.text }}</p>
          <p v-if="item.source_ids?.length" class="muted">제안 근거 — {{ item.source_ids.map(sourceLabel).join(', ') }}</p>
          <label>이용 대상<select :value="audience[item.item_id] ?? 'COMMON'" @change="audience[item.item_id] = ($event.target as HTMLSelectElement).value as RequestItem['audience']">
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
.consultation-card { min-width: 0; }
.consultation-card legend { display: flex; gap: 7px; align-items: center; color: var(--accent); font-weight: 750; }
.consult-result { display: grid; gap: 9px; padding: 14px; border: 1px solid var(--border); border-radius: 12px; background: var(--soft); }
.consult-result h3, .consult-result ul { margin: 0; }
.consult-result ul { padding-inline-start: 1.3rem; }
.consult-counts { display: flex; flex-wrap: wrap; gap: 10px; font-weight: 650; }
</style>

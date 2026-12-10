<script setup lang="ts">
import { onMounted, onUnmounted, ref } from 'vue'
import { getInspection, getReviewPolicy, latestReview, listInspections, readReview, startReview } from './change-api'
import type { Guide, Inspection, Job, Policy } from './change-api'

const props = defineProps<{ workspaceId: string; client: boolean }>()
const inspections = ref<Inspection[]>([])
const selected = ref('')
const current = ref<Inspection | null>(null)
const policy = ref<Policy | null>(null)
const job = ref<Job<Guide> | null>(null)
const busy = ref(false)
const consent = ref(false)
const info = ref('')
const pending = new AbortController()
let key = ''
onUnmounted(() => pending.abort())

async function act(action: () => Promise<void>) {
  busy.value = true
  info.value = ''
  try { await action() }
  catch { if (!pending.signal.aborted) info.value = '검수 기록을 확인하지 못했습니다. 다시 조회하거나 수동 검수를 진행할 수 있습니다.' }
  finally { busy.value = false }
}
async function load() {
  inspections.value = (await listInspections(props.workspaceId)).items
  policy.value = props.client ? await getReviewPolicy() : null
}
onMounted(() => act(load))

function openInspection() {
  current.value = null
  consent.value = false
  job.value = null
  key = ''
  if (!selected.value) return
  return act(async () => {
    current.value = await getInspection(selected.value)
    if (current.value.basisCurrent) job.value = (await latestReview(selected.value)).job
  })
}

function guide() {
  return act(async () => {
    if (!current.value?.basisCurrent || !consent.value || !policy.value) return
    const row = current.value
    if (job.value?.status === 'FAILED') key = ''
    key ||= crypto.randomUUID()
    job.value = await startReview(row, policy.value.version, key)
    const id = job.value.aiRunId
    for (let i = 0; i < 42 && !pending.signal.aborted; i++) {
      job.value = await readReview(id, pending.signal)
      if (!['PENDING', 'RUNNING'].includes(job.value.status)) return
      await new Promise(resolve => setTimeout(resolve, 800))
    }
    if (!pending.signal.aborted) info.value = '검수 안내를 작성 중입니다. 납품본을 다시 선택해 상태를 조회할 수 있습니다.'
  })
}
</script>

<template>
  <section class="review fields" aria-labelledby="review-title">
    <h2 id="review-title">계약 기준 검수</h2>
    <p v-if="info" role="alert">{{ info }}</p>
    <p v-if="!inspections.length && !busy">등록된 검수 기록이 없습니다.</p>
    <label v-if="inspections.length">검수 납품본
      <select v-model="selected" :disabled="busy" @change="openInspection">
        <option value="">납품본 선택</option>
        <option v-for="row in inspections" :key="row.inspectionId" :value="row.inspectionId">
          납품 {{ row.delivery.deliveryNo }}차 · 검수 {{ row.attemptNo }}차
        </option>
      </select>
    </label>
    <template v-if="current">
      <p>계약 리비전 {{ current.revisionId }} · 납품 {{ current.delivery.deliveryNo }}차</p>
      <ul><li v-for="criterion in current.criteria" :key="criterion.criterionId">{{ criterion.title }} · {{ criterion.expectedResult }}</li></ul>
      <p v-if="!current.basisCurrent">이전 납품본의 검수 기록입니다.</p>
      <template v-else-if="client && policy && current.status === 'OPEN'">
        <details><summary>AI 검수 안내 이용 정책</summary><p>{{ policy.content }}</p></details>
        <label class="consent"><input v-model="consent" type="checkbox"> AI 검수 안내 이용에 동의합니다.</label>
        <button :disabled="busy || !consent" type="button" @click="guide">AI 검수 안내 요청</button>
      </template>
      <div v-if="job" aria-live="polite">
        <p v-if="job.status === 'FAILED'">AI 안내를 완료하지 못했습니다. 계약 기준으로 수동 검수를 진행할 수 있습니다.</p>
        <p v-else-if="job.status === 'STALE'">검수 기준이 바뀌었습니다. 최신 납품본을 선택해 주세요.</p>
        <p v-else-if="!job.result">검수 안내를 작성 중입니다.</p>
        <template v-else>
          <h3>AI 검수 절차 초안</h3>
          <p>실행 전 · 합격 판정 전</p>
          <article v-for="item in job.result.guide_items" :key="item.criterion_id">
            <strong>{{ item.expected_result }}</strong>
            <ol><li v-for="step in item.steps" :key="step">{{ step }}</li></ol>
            <small>근거 {{ item.source_ids.join(', ') }}</small>
          </article>
          <ul v-if="job.result.missing_environment.length" aria-label="추가로 확인할 환경과 증빙">
            <li v-for="missing in job.result.missing_environment" :key="missing">{{ missing }}</li>
          </ul>
        </template>
      </div>
    </template>
  </section>
</template>

<style scoped>
.review { display: grid; gap: .75rem; padding: clamp(1rem, 3vw, 1.6rem); margin-top: 1rem;
  background: var(--paper); border: 1px solid var(--border); border-radius: 16px; overflow-wrap: anywhere; }
label { display: grid; gap: .5rem; }
select { width: 100%; font: inherit; padding: .6rem; border: 1px solid var(--border); border-radius: 6px; }
.consent { display: flex; }
button { justify-self: start; background: var(--blue); color: white; border: 0; border-radius: 7px; padding: .7rem 1rem; }
button:disabled { opacity: .65; }
article { margin-top: .75rem; padding-top: .75rem; border-top: 1px solid var(--border); }
small { color: var(--muted); }
</style>

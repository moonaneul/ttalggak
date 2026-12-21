<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref } from 'vue'
import { Sparkles } from 'lucide-vue-next'
import { ApiError, getInspection, getReviewPolicy, latestReview, listInspections, readReview, startReview } from './change-api'
import type { Guide, Inspection, Job, Policy } from './change-api'
import { inspectionStatusLabels, labels } from './contract-format'
import ManualInspection from './ManualInspection.vue'

const props = defineProps<{
  workspaceId: string; client: boolean; archived: boolean; initialInspection: string | null
  initialHelp?: string; showCurrent?: boolean
}>()
const emit = defineEmits<{ inspectionUpdated: [] }>()
const panel = ref<HTMLElement>()
const manualSection = ref<HTMLElement>()
const inspections = ref<Inspection[]>([])
const selected = ref('')
const cursor = ref<string | null>(null)
const manualBusy = ref(false)
const manualRevision = ref(0)
const current = ref<Inspection | null>(null)
const accessPending = computed(() => current.value?.reviewTiming?.startRule === 'ACCESS_CONFIRMED'
  && !current.value.reviewTiming.startsAt)
const reviewTime = new Intl.DateTimeFormat('ko-KR', { dateStyle: 'medium', timeStyle: 'short', timeZone: 'Asia/Seoul' })
const linkedHelpInspection = ref<string>()
const choices = computed(() => {
  const opened = current.value
  return opened && !inspections.value.some(item => item.inspectionId === opened.inspectionId)
    ? [...inspections.value, opened] : inspections.value
})
const policy = ref<Policy | null>(null)
const job = ref<Job<Guide> | null>(null)
const busy = ref(false)
const consent = ref(false)
const info = ref('')
const pending = new AbortController()
let key = ''
let guideGeneration = 0
let activeOperations = 0
onUnmounted(() => pending.abort())

function criterion(id: string) {
  return current.value?.criteria.find(item => item.criterionId === id)
}
function criterionTitle(id: string) {
  return criterion(id)?.title
}
function submittedVerification(id: string) {
  return current.value?.delivery.checks.find(item => item.criterionId === id)?.verification
}

function focusManual(id?: string) {
  const section = manualSection.value
  const criterion = id && section?.querySelector<HTMLElement>(`[data-criterion-id="${CSS.escape(id)}"]`)
  if (criterion) criterion.focus()
  else section?.focus()
}

async function act(action: () => Promise<void>, onError = '검수 정보를 불러오지 못했어요. 다시 조회해 주세요.') {
  activeOperations++
  busy.value = true
  info.value = ''
  try { await action() }
  catch { if (!pending.signal.aborted) info.value = onError }
  finally {
    activeOperations--
    busy.value = activeOperations > 0
  }
}
async function load(append = false) {
  const response = await listInspections(props.workspaceId, append ? cursor.value ?? undefined : undefined)
  inspections.value = append ? [...inspections.value, ...response.items] : response.items
  cursor.value = response.nextCursor
  if (!append && props.client && !props.archived) {
    policy.value = await getReviewPolicy().catch(() => null)
  }
}

onMounted(async () => {
  await act(load)
  const initial = props.initialInspection ?? (props.showCurrent
    ? (inspections.value.find(item => item.basisCurrent) ?? inspections.value[0])?.inspectionId
    : undefined)
  if (initial) {
    if (props.initialHelp) linkedHelpInspection.value = initial
    selected.value = initial
    await openInspection()
  }
  const opened = initial !== undefined && current.value?.inspectionId === initial
  if (opened && props.initialHelp) return
  if (props.showCurrent || opened) {
    await nextTick()
    panel.value?.focus()
  }
})

function inspectionUpdated(updated: Inspection) {
  guideGeneration++
  current.value = updated
  job.value = null
  consent.value = false
  key = ''
  inspections.value = inspections.value.map(item => item.inspectionId === updated.inspectionId ? updated : item)
  if (updated.status !== 'OPEN') emit('inspectionUpdated')
}

function openInspection() {
  manualRevision.value++
  current.value = null
  consent.value = false
  job.value = null
  key = ''
  const generation = ++guideGeneration
  const id = selected.value
  if (!id) return
  return act(async () => {
    const row = await getInspection(id)
    if (pending.signal.aborted || generation !== guideGeneration) return
    if (row.workspaceId !== props.workspaceId) throw new ApiError(404, 'RESOURCE_NOT_FOUND')
    current.value = row
    if (row.basisCurrent) {
      const latest = await latestReview(id).catch(() => null)
      if (generation === guideGeneration) job.value = latest?.job ?? null
    }
  })
}

function refreshGuide() {
  return act(async () => {
    const row = current.value
    if (!row?.basisCurrent) return
    const generation = ++guideGeneration
    const latest = await latestReview(row.inspectionId)
    if (pending.signal.aborted || generation !== guideGeneration || current.value?.inspectionId !== row.inspectionId) return
    job.value = latest.job ?? null
  }, 'AI 검수 안내를 다시 확인하지 못했어요.')
}

function guide() {
  return act(async () => {
    if (!current.value?.basisCurrent || !consent.value || !policy.value) return
    const row = current.value
    const generation = ++guideGeneration
    if (job.value?.status === 'FAILED') key = ''
    key ||= crypto.randomUUID()
    const started = await startReview(row, policy.value.version, key).catch(cause => {
      if (generation === guideGeneration) throw cause
      return null
    })
    if (!started || generation !== guideGeneration) return
    job.value = started
    const id = started.aiRunId
    for (let i = 0; i < 42 && !pending.signal.aborted; i++) {
      if (generation !== guideGeneration) return
      const result = await readReview(id, pending.signal).catch(cause => {
        if (generation === guideGeneration) throw cause
        return null
      })
      if (!result || generation !== guideGeneration) return
      job.value = result
      if (!['PENDING', 'RUNNING'].includes(job.value.status)) return
      await new Promise(resolve => setTimeout(resolve, 800))
    }
    if (!pending.signal.aborted && generation === guideGeneration) info.value = '검수 안내를 작성 중입니다. 납품본을 다시 선택해 상태를 조회할 수 있습니다.'
  }, 'AI 검수 안내를 받지 못했어요. 계약 기준으로 직접 검수할 수 있어요.')
}
</script>

<template>
  <section ref="panel" class="review fields" tabindex="-1" aria-labelledby="review-title">
    <h2 id="review-title">계약 기준 검수</h2>
    <p v-if="info" role="alert">{{ info }}</p>
    <p v-if="!inspections.length && !busy && !info">등록된 검수 기록이 없습니다.</p>
    <button v-if="!inspections.length && info" type="button" :disabled="busy" @click="act(load)">검수 목록 다시 불러오기</button>
    <div v-if="choices.length" class="inspection-select">
      <label for="review-delivery">검수 납품본</label>
      <select id="review-delivery" v-model="selected" :disabled="busy || manualBusy" @change="openInspection">
        <option value="">납품본 선택</option>
        <option v-for="row in choices" :key="row.inspectionId" :value="row.inspectionId">
          납품 {{ row.delivery.deliveryNo }}차 · 검수 {{ row.attemptNo }}차 · {{ inspectionStatusLabels[row.status] ?? row.status }}
        </option>
      </select>
    </div>
    <button v-if="cursor" type="button" :disabled="busy || manualBusy" @click="act(() => load(true))">이전 검수 더 보기</button>
    <button v-if="selected && !current && info" type="button" :disabled="busy" @click="openInspection">검수 다시 불러오기</button>
    <template v-if="current">
      <dl class="facts">
        <div><dt>검수 대상</dt><dd>납품 {{ current.delivery.deliveryNo }}차</dd></div>
        <div v-if="current.reviewTiming"><dt>계약상 {{ current.reviewTiming.recheck ? '재검수' : '검수' }} 기간</dt>
          <dd>{{ labels[current.reviewTiming.startRule] }}부터 {{ current.reviewTiming.durationDays }}일</dd>
        </div>
        <div v-if="current.reviewTiming?.startsAt"><dt>검수 시작 기준 시각</dt>
          <dd><time :datetime="current.reviewTiming.startsAt">{{ reviewTime.format(new Date(current.reviewTiming.startsAt)) }}</time> (한국 시간)</dd>
        </div>
        <div><dt>계약상 {{ current.reviewTiming?.recheck ? '재검수' : '검수' }} 기한</dt>
          <dd v-if="current.reviewDeadlineAt"><time :datetime="current.reviewDeadlineAt">{{ reviewTime.format(new Date(current.reviewDeadlineAt)) }}</time> (한국 시간)</dd>
          <dd v-else>{{ accessPending ? '납품본 접근 확인 대기' : '기한 미산정' }}</dd>
        </div>
      </dl>
      <RouterLink v-if="accessPending && current.basisCurrent && current.status === 'OPEN' && client && !archived"
                  :to="{ name: 'projects', query: { workspace: workspaceId, section: 'delivery' } }"
                  class="button-link access-link">납품본 접근 확인하기</RouterLink>
      <details v-if="current.basisCurrent && current.status === 'OPEN' && !archived" class="deadline-help">
        <summary>법정 검사 통지 기한 확인</summary>
        <p>거래에 적용되는 법정 기한은 위탁 유형, 목적물 수령일 및 예외를 확인해 별도로 판단해 주세요.</p>
        <a href="https://www.law.go.kr/lsLinkCommonInfo.do?chrClsCd=010202&amp;lsJoLnkSeq=1033916807" target="_blank" rel="noopener noreferrer">국가법령정보센터 하도급법 제9조</a>
      </details>
      <section class="guide-card fields" aria-label="AI 검수 도우미">
        <div class="guide-header"><span class="guide-icon"><Sparkles :size="21" aria-hidden="true" /></span><div><h3>AI 검수 도우미</h3><p>계약 기준에 맞는 확인 방법과 예상 결과를 안내해 줘요.</p></div></div>
      <p v-if="!current.basisCurrent">이전 납품본의 검수 기록입니다.</p>
      <template v-else-if="client && !archived && policy && current.status === 'OPEN'">
        <details><summary>AI 검수 안내 이용 정책</summary><p>{{ policy.content }}</p></details>
        <label class="consent"><input v-model="consent" type="checkbox"> AI 검수 안내 이용에 동의합니다.</label>
        <button :disabled="busy || manualBusy || !consent || job?.status === 'PENDING' || job?.status === 'RUNNING'" type="button" class="primary" @click="guide">AI 검수 안내 요청</button>
      </template>
      <p v-else-if="client && !archived && !policy && current.status === 'OPEN'">AI 검수 안내를 불러오지 못했어요. 계약 기준으로 직접 검수할 수 있어요.</p>
      <div v-if="job" class="guide-results fields" aria-live="polite">
        <p v-if="job.status === 'FAILED'">AI 안내를 완료하지 못했습니다. 계약 기준으로 수동 검수를 진행할 수 있습니다.</p>
        <p v-else-if="job.status === 'STALE'">검수 기준이 바뀌었습니다. 최신 납품본을 선택해 주세요.</p>
        <p v-else-if="!job.result">검수 안내를 작성 중입니다.</p>
        <template v-else>
          <div class="guide-heading"><h3>AI 검수 절차 초안</h3><span class="badge" data-state="COMPLETE">안내 생성 완료</span></div>
          <p class="muted">실행 전 · 합격 판정 전</p>
          <article v-for="(item, index) in job.result.guide_items" :key="item.criterion_id" class="guide-step">
            <span class="guide-number">{{ index + 1 }}</span>
            <h4>{{ criterionTitle(item.criterion_id) ?? '검수 항목' }}</h4>
            <p class="expected-result"><strong>계약의 예상 결과</strong> {{ item.expected_result }}</p>
            <div v-if="criterion(item.criterion_id)" class="guide-basis">
              <p v-if="criterion(item.criterion_id)?.method"><strong>계약에서 정한 확인 방법</strong> {{ criterion(item.criterion_id)?.method }}</p>
              <p v-if="criterion(item.criterion_id)?.environmentNote"><strong>필요 환경</strong> {{ criterion(item.criterion_id)?.environmentNote }}</p>
              <p v-if="submittedVerification(item.criterion_id)?.testInput"><strong>개발자가 제출한 시험 입력</strong> {{ submittedVerification(item.criterion_id)?.testInput }}</p>
              <p v-if="submittedVerification(item.criterion_id)?.testEnvironment"><strong>개발자가 제출한 시험 환경</strong> {{ submittedVerification(item.criterion_id)?.testEnvironment }}</p>
              <p v-if="criterion(item.criterion_id)?.developerEvidence"><strong>개발자 확인 자료</strong> {{ criterion(item.criterion_id)?.developerEvidence }}</p>
            </div>
            <strong class="muted">확인 순서</strong>
            <ol><li v-for="step in item.steps" :key="step">{{ step }}</li></ol>
            <details><summary>근거 식별자</summary><small>{{ item.source_ids.join(', ') }}</small></details>
            <button v-if="criterionTitle(item.criterion_id)" type="button" @click="focusManual(item.criterion_id)">이 계약 항목 직접 확인</button>
          </article>
          <template v-if="job.result.missing_environment.length">
            <h4>추가로 확인할 환경과 증빙</h4>
            <ul aria-label="추가로 확인할 환경과 증빙">
              <li v-for="missing in job.result.missing_environment" :key="missing">{{ missing }}</li>
            </ul>
            <p v-if="client && !archived && current.basisCurrent && current.status === 'OPEN'">직접 확인하기 어려운 항목은 검수 결과에 확인 어려움 또는 증빙 대기를 기록한 뒤 개발자에게 도움을 요청할 수 있어요.</p>
            <button type="button" @click="focusManual()">직접 검수 항목으로 이동</button>
          </template>
        </template>
      </div>
      <p v-if="current.basisCurrent && !job && !client" class="muted">의뢰인이 AI 검수 안내를 요청하면 계약별 확인 방법을 함께 볼 수 있어요.</p>
      <button v-if="current.basisCurrent && !busy && !manualBusy" type="button" class="guide-refresh" @click="refreshGuide">AI 안내 최신 결과 확인</button>
      </section>
      <div ref="manualSection" tabindex="-1" aria-label="계약 항목별 직접 검수">
        <ManualInspection :key="manualRevision" :row="current" :client="client" :archived="archived"
                        :initial-help="current.inspectionId === linkedHelpInspection ? initialHelp : undefined"
                        @updated="inspectionUpdated" @refresh="openInspection" @busy="manualBusy = $event" />
      </div>

    </template>
  </section>
</template>

<style scoped>
.review { display: grid; gap: .75rem; padding: clamp(1rem, 3vw, 1.6rem); margin-top: 1rem;
  background: var(--paper); border: 1px solid var(--border); border-radius: 16px; overflow-wrap: anywhere; }
.inspection-select { display: grid; gap: .5rem; }
select { width: 100%; font: inherit; padding: .6rem; border: 1px solid var(--border); border-radius: 6px; }
.access-link { justify-self: start; }
.deadline-help { font-size: .9rem; }
.deadline-help a { text-decoration: underline; }
.consent { display: flex; }
button { justify-self: start; background: var(--blue); color: white; border: 0; border-radius: 7px; padding: .7rem 1rem; }
button:disabled { opacity: .65; }
article { margin-top: .75rem; padding-top: .75rem; border-top: 1px solid var(--border); }
small { color: var(--muted); }
.guide-card { min-width: 0; border: 1px solid var(--border); border-radius: 13px; padding: clamp(14px,2.4vw,20px); background: var(--paper); }
.guide-header { display: flex; align-items: flex-start; gap: 12px; }
.guide-header h3, .guide-header p, .guide-heading h3 { margin: 0; }
.guide-header p { margin-top: 4px; font-size: 13px; color: var(--muted); }
.guide-icon { flex-shrink: 0; display: grid; place-items: center; width: 42px; height: 42px; border-radius: 10px; color: var(--accent); background: var(--accent-soft); }
.guide-heading { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; justify-content: space-between; }
.guide-step { position: relative; margin: 0; display: grid; gap: 7px; border: 1px solid var(--border); border-radius: 9px; padding: 12px; }
.guide-step h4, .guide-step p, .guide-basis { display: grid; gap: 7px; padding: 10px; border-radius: 6px; background: var(--soft); overflow-wrap: anywhere; }
.guide-basis strong { display: block; font-size: 13px; }
.guide-step ol { margin: 0; }
.guide-basis { display: grid; gap: 7px; padding: 10px; border-radius: 6px; background: var(--soft); overflow-wrap: anywhere; }
.guide-basis strong { display: block; font-size: 13px; }
.guide-step ol { padding-left: 1.25rem; }
.guide-number { width: fit-content; background: var(--accent-soft); color: var(--accent); font-weight: 760; padding: 3px 8px; border-radius: 5px; }
.expected-result { background: var(--soft); border-radius: 6px; padding: 8px; }
.guide-refresh { background: var(--paper); color: var(--accent); border: 1px solid var(--border); }
</style>

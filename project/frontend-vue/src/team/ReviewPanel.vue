<script setup lang="ts">
import { displayText } from "./display-label"
import HelpTip from "./HelpTip.vue"
import DataNotice from './DataNotice.vue'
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
const guideVisible = ref(false)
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
const refreshRequired = ref(false)
const startingGuide = ref(false)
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

async function focusManual(id?: string) {
  guideVisible.value = false
  await nextTick()
  const section = manualSection.value
  const criterion = id && section?.querySelector<HTMLElement>(`[data-criterion-id="${CSS.escape(id)}"]`)
  if (criterion) criterion.focus()
  else section?.focus()
}

async function act(action: () => Promise<void>, onError = '검수 정보를 불러오지 못했어요. 다시 시도해 주세요.') {
  activeOperations++
  busy.value = true
  info.value = ''
  try { await action() }
  catch (cause) {
    if (!pending.signal.aborted) {
      info.value = cause instanceof ApiError && cause.code === 'AI_SERVICE_NOT_CONFIGURED'
        ? '지금은 AI 검수 안내를 이용할 수 없어요. 직접 검수할 수 있어요.'
        : onError
    }
  }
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
  refreshRequired.value = startingGuide.value = false
  guideGeneration++
  current.value = updated
  job.value = null
  consent.value = false
  key = ''
  inspections.value = inspections.value.map(item => item.inspectionId === updated.inspectionId ? updated : item)
  if (updated.status !== 'OPEN') emit('inspectionUpdated')
}

function openInspection() {
  refreshRequired.value = startingGuide.value = false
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
    if (row.inspectionId !== id || row.workspaceId !== props.workspaceId ||
        row.delivery.deliveryId !== row.deliveryId || row.delivery.revisionId !== row.revisionId) throw new ApiError(404, 'RESOURCE_NOT_FOUND')
    guideVisible.value = props.client && !props.initialHelp && row.attemptNo === 1 && row.basisCurrent && row.status === 'OPEN' && !props.archived
    current.value = row
    if (row.basisCurrent) {
      const latest = await latestReview(id).catch(() => null)
      if (generation === guideGeneration && !pending.signal.aborted) showLatest(row, latest)
    }
  })
}

function showLatest(row: Inspection, latest: Awaited<ReturnType<typeof latestReview>> | null) {
  if (!latest?.job) { job.value = null; return }
  if (!latest.basisCurrent || latest.inspectionId !== row.inspectionId || latest.deliveryId !== row.deliveryId ||
      latest.inspectionVersion !== row.rowVersion || latest.evidenceEpoch !== row.delivery.evidenceEpoch) {
    invalidateGuide()
    return
  }
  if (latest.job.status === 'STALE') {
    job.value = null
    info.value = '이전 검수 안내의 기준이 바뀌었어요. 현재 기준으로 새 안내를 요청해 주세요.'
    return
  }
  display(row, latest.job)
}

function refreshGuide() {
  return act(async () => {
    const row = current.value
    if (!row?.basisCurrent) return
    const generation = ++guideGeneration
    const latest = await latestReview(row.inspectionId)
    if (pending.signal.aborted || generation !== guideGeneration || current.value?.inspectionId !== row.inspectionId) return
    showLatest(row, latest)
  }, 'AI 검수 안내를 다시 확인하지 못했어요.')
}

function invalidateGuide() {
  refreshRequired.value = true
  job.value = null
  consent.value = false
  key = ''
  info.value = '검수 기준이 바뀌었습니다. 최신 검수 정보를 불러와 주세요.'
}

function display(row: Inspection, next: Job<Guide>, validateOnly = false) {
  if (next.status === 'SUCCEEDED') {
    const items = next.result?.guide_items ?? []
    if (!Array.isArray(items) || items.some(item => !item || !Array.isArray(item.steps))) return invalidateGuide()
    const ids = new Set(items.map(item => item.criterion_id))
    if (next.result?.execution_status !== 'NOT_EXECUTED' || next.result.overall_acceptance !== 'NOT_DECIDED' ||
        !items.length || ids.size !== items.length || ids.size !== row.criteria.length ||
        !row.criteria.every(item => ids.has(item.criterionId)) ||
        !items.every(item => Array.isArray(item.source_ids) && item.source_ids.includes('agreement-' + row.revisionId + '-criterion-' + item.criterion_id))) {
      invalidateGuide()
      return
    }
  }
  if (next.status === 'STALE') {
    invalidateGuide()
    return
  }
  if (!validateOnly) job.value = next
}

function excerpts(row: Inspection, item: Guide['guide_items'][number]) {
  const criterion = row.criteria.find(c => c.criterionId === item.criterion_id)
  if (!criterion) return []
  const id = 'agreement-' + row.revisionId + '-criterion-' + item.criterion_id
  const lines = [
    { source: id, label: '계약상 기대 결과', text: criterion.expectedResult },
    { source: id + '-method', label: '검수 방법', text: criterion.method },
    { source: id + '-environment', label: '검수 환경', text: criterion.environmentNote },
  ]
  // The correction row, the original request and the criterion have different IDs.
  const delivery = row.delivery
  if (delivery.deliveryId === row.deliveryId && delivery.revisionId === row.revisionId) {
    const fix = delivery.corrections.find(c => c.criterionId === item.criterion_id)
    if (fix?.correctionId && /^[1-9][0-9]{0,18}$/.test(fix.correctionId)) {
      const source = 'delivery-' + delivery.deliveryId + '-correction-' + fix.correctionId
      lines.push(
        { source: source + '-observed', label: '이전 검수에서 발견한 문제', text: fix.observedProblem },
        { source: source + '-work', label: '개발자가 수정한 내용', text: fix.correctionText },
        { source: source + '-verification', label: '개발자가 수정 후 확인한 결과', text: fix.verificationText },
      )
    }
  }
  return lines.filter(line => line.text && item.source_ids.includes(line.source))
}

// A run may finish after a new inspection or delivery superseded its inputs.
async function verifyCompleted(row: Inspection, result: Job<Guide>, generation: number) {
  display(row, result, true)
  if (refreshRequired.value) return
  job.value = null
  const latest = await latestReview(row.inspectionId)
  if (pending.signal.aborted || generation !== guideGeneration) return
  if (latest?.job?.aiRunId !== result.aiRunId || latest.job.status !== 'SUCCEEDED') {
    invalidateGuide()
    return
  }
  showLatest(row, latest)
}

function guide() {
  if (busy.value || manualBusy.value || refreshRequired.value) return
  return act(async () => {
    if (!current.value?.basisCurrent || !consent.value || !policy.value) return
    const row = current.value
    const generation = ++guideGeneration
    // Retransmit an uncertain POST with the same key. A confirmed POST ends that operation.
    key ||= crypto.randomUUID()
    // Hide the previous guide as soon as the request starts. Keep it on POST failure.
    startingGuide.value = true
    let started: Job<Guide>
    try {
      started = await startReview(row, policy.value.version, key)
    } catch (cause) {
      if (generation !== guideGeneration) return
      if (cause instanceof ApiError && [401, 403, 404, 409].includes(cause.status)) {
        invalidateGuide()
        if (cause.status !== 409) info.value = '검수 안내에 접근할 수 없어요. 로그인과 권한을 확인해 주세요.'
        if (cause.code === 'AI_ALREADY_RUNNING') info.value = '진행 중인 검수 안내가 있어요. 최신 검수 정보를 불러와 주세요.'
        return
      }
      if (job.value?.status === 'SUCCEEDED') {
        info.value = '새 안내를 요청하지 못했어요. 아래에는 이전 검수 안내가 표시됩니다.'
        return
      }
      throw cause
    } finally {
      if (generation === guideGeneration) startingGuide.value = false
    }
    if (generation !== guideGeneration) return
    key = ''
    if (started.status === 'SUCCEEDED') {
      await verifyCompleted(row, started, generation)
      return
    }
    display(row, started)
    if (!job.value) return
    const id = started.aiRunId
    for (let i = 0; i < 42 && !pending.signal.aborted; i++) {
      if (generation !== guideGeneration) return
      const result = await readReview(id, pending.signal).catch(cause => {
        if (generation === guideGeneration) throw cause
        return null
      })
      if (!result || generation !== guideGeneration) return
      if (result.aiRunId !== id) {
        job.value = null
        info.value = '요청한 검수 안내와 응답이 일치하지 않아요. 납품본을 다시 선택해 주세요.'
        return
      }
      if (result.status === 'SUCCEEDED') {
        await verifyCompleted(row, result, generation)
        return
      }
      display(row, result)
      if (!['PENDING', 'RUNNING'].includes(result.status)) return
      await new Promise(resolve => setTimeout(resolve, 800))
    }
    if (!pending.signal.aborted && generation === guideGeneration) info.value = '검수 안내를 작성 중입니다. 납품본을 다시 선택해 상태를 조회할 수 있습니다.'
  }, 'AI 검수 안내를 받지 못했어요. 계약 기준으로 직접 검수할 수 있어요.')
}
</script>

<template>
  <section ref="panel" class="review fields" tabindex="-1" aria-labelledby="review-title">
    <h2 id="review-title">{{ current && current.attemptNo > 1 ? '수정 사항 재검수' : '계약 기준 검수' }}</h2>
    <p v-if="info" role="alert">{{ info }}</p>
    <p v-if="!inspections.length && !busy && !info">아직 검수 기록이 없어요.</p>
    <button v-if="!inspections.length && info" type="button" :disabled="busy" @click="act(load)">검수 목록 다시 불러오기</button>
    <div v-if="choices.length" class="inspection-select">
      <label for="review-delivery">검수 납품본</label>
      <select id="review-delivery" v-model="selected" :disabled="manualBusy" @change="openInspection">
        <option value="">납품본 선택</option>
        <option v-for="row in choices" :key="row.inspectionId" :value="row.inspectionId">
          납품본 #{{ row.delivery.deliveryNo }} · 검수 {{ row.attemptNo }}차 · {{ inspectionStatusLabels[row.status] ?? row.status }}
        </option>
      </select>
    </div>
    <button v-if="cursor" type="button" :disabled="busy || manualBusy" @click="act(() => load(true))">이전 검수 더 보기</button>
    <button v-if="selected && !current && info" type="button" :disabled="busy" @click="openInspection">검수 다시 불러오기</button>
    <template v-if="current">
      <dl class="term-list">
        <div v-if="current.reviewTiming"><dt>계약상 {{ current.reviewTiming.recheck ? '재검수' : '검수' }} 기간</dt>
          <dd>{{ labels[current.reviewTiming.startRule] ?? '검수 시작일' }}부터 {{ current.reviewTiming.durationDays }}일</dd>
        </div>
        <div v-if="current.reviewTiming?.startsAt"><dt>{{ current.reviewTiming.recheck ? '재검수' : '검수' }} 시작</dt>
          <dd><time :datetime="current.reviewTiming.startsAt">{{ reviewTime.format(new Date(current.reviewTiming.startsAt)) }}</time></dd>
        </div>
        <div><dt>계약상 {{ current.reviewTiming?.recheck ? '재검수' : '검수' }} 기한</dt>
          <dd v-if="current.reviewDeadlineAt"><time :datetime="current.reviewDeadlineAt">{{ reviewTime.format(new Date(current.reviewDeadlineAt)) }}</time></dd>
          <dd v-else>{{ accessPending ? '자료를 열어 본 뒤 확인해 주세요' : '아직 정해지지 않았어요' }}</dd>
        </div>
      </dl>
      <RouterLink v-if="accessPending && current.basisCurrent && current.status === 'OPEN' && client && !archived"
                  :to="{ name: 'projects', query: { workspace: workspaceId, section: 'delivery' } }"
                  class="button-link access-link">납품 자료 확인하기</RouterLink>
      <div class="review-nav" role="group" aria-label="검수 화면 전환">
        <button type="button" :aria-pressed="!guideVisible" @click="guideVisible=false">{{ current.attemptNo > 1 ? '수정 내역과 재검수' : '검수 결과' }}</button>
        <button type="button" :aria-pressed="guideVisible" @click="guideVisible=true"><Sparkles :size="16" aria-hidden="true" /> AI 검수 안내</button>
      </div>
      <section v-show="guideVisible" class="guide-card fields" aria-label="AI 검수 도우미">
        <div class="guide-header"><span class="guide-icon"><Sparkles :size="21" aria-hidden="true" /></span><div><h3><HelpTip label="검수 안내"><template #anchor>AI 검수 도우미</template>계약에 맞춰 무엇을 어떻게 확인할지, 어떤 결과가 나와야 하는지 알려드려요. 직접 확인한 결과만 기록에 남아요.</HelpTip></h3></div></div>
      <p v-if="!current.basisCurrent">이전 납품본의 검수 기록</p>
      <button v-else-if="refreshRequired" type="button" :disabled="busy || manualBusy" @click="openInspection">최신 검수 정보 불러오기</button>
      <template v-else-if="client && !archived && policy && current.status === 'OPEN'">
        <div class="guide-controls">
        <label class="consent"><input v-model="consent" type="checkbox"> AI 검수 안내 이용에 동의합니다.</label>
        <DataNotice title="데이터 이용 안내">{{ policy.content }}</DataNotice>
        <button :disabled="busy || manualBusy || !consent || job?.status === 'PENDING' || job?.status === 'RUNNING'" type="button" class="primary" @click="guide">{{ job?.result ? '다시 요청' : '검수 방법 받기' }}</button></div>
      </template>
      <p v-else-if="client && !archived && !policy && current.status === 'OPEN'">AI 안내를 불러오지 못했어요. 직접 검수해 주세요.</p>
      <div v-if="job && !startingGuide" :data-review-run="job.aiRunId" class="guide-results fields" aria-live="polite">
        <p v-if="job.status === 'FAILED'">AI 안내를 받지 못했어요. 직접 검수해 주세요.</p>
        <p v-else-if="job.status === 'STALE'">검수 기준이 바뀌었어요. 최신 납품본을 선택해 주세요.</p>
        <p v-else-if="!job.result">{{ job.status === 'PENDING' ? '검수 안내 대기 중…' : '검수 방법 정리 중…' }}</p>
        <template v-else>
          <div class="guide-heading"><h3>항목별 확인 방법</h3><span class="badge" data-state="COMPLETE">안내 준비 완료</span></div>

          <article v-for="item in job.result.guide_items" :key="job.aiRunId + '/' + item.criterion_id" :data-review-key="job.aiRunId + '/' + item.criterion_id" class="guide-step">

            <h4>{{ criterionTitle(item.criterion_id) ?? '검수 항목' }}</h4>
            <div class="inspection-guide-body">
            <section class="contract-basis">
            <p class="expected-result"><strong>계약에서 약속한 결과</strong> {{ displayText(criterion(item.criterion_id)?.expectedResult) }}</p>
            <div v-if="criterion(item.criterion_id)" class="guide-basis">
              <p v-if="criterion(item.criterion_id)?.method"><strong>계약에서 정한 확인 방법</strong> {{ criterion(item.criterion_id)?.method }}</p>
              <p v-if="criterion(item.criterion_id)?.environmentNote"><strong>준비할 기기와 환경</strong> {{ displayText(criterion(item.criterion_id)?.environmentNote) }}</p>
            </div>
            </section>
            <section v-if="submittedVerification(item.criterion_id)?.testInput || submittedVerification(item.criterion_id)?.testEnvironment || criterion(item.criterion_id)?.developerEvidence" class="verification-basis">
              <strong>개발자가 테스트한 내용</strong>
              <p v-if="submittedVerification(item.criterion_id)?.testInput"><strong>테스트에 사용한 값</strong> {{ displayText(submittedVerification(item.criterion_id)?.testInput) }}</p>
              <p v-if="submittedVerification(item.criterion_id)?.testEnvironment"><strong>테스트 환경</strong> {{ displayText(submittedVerification(item.criterion_id)?.testEnvironment) }}</p>
              <p v-if="criterion(item.criterion_id)?.developerEvidence"><strong>개발자 확인 자료</strong> {{ displayText(criterion(item.criterion_id)?.developerEvidence) }}</p>
            </section>
            <section class="guide-instructions">
            <strong><Sparkles :size="17" aria-hidden="true" /> AI가 제안한 확인 순서</strong>
            <ol class="check-steps" aria-label="확인 순서"><li v-for="(step,i) in item.steps" :key="i">{{ step }}</li></ol>
            </section>
            </div>

            <details v-if="item.source_ids.length">
              <summary>안내에 참고한 원문 보기</summary>
              <small>자료 번호 · {{ item.source_ids.join(', ') }}</small>
              <p v-if="item.source_ids.length > excerpts(current, item).length" class="muted">일부 자료는 원문을 불러올 수 없어 번호만 표시했어요.</p>
              <dl class="guide-basis">
                <div v-for="line in excerpts(current, item)" :key="line.source">
                  <dt>{{ line.label }}</dt>
                  <dd :data-review-source="line.source">{{ line.text }}</dd>
                </div>
              </dl>
            </details>
            <button v-if="criterionTitle(item.criterion_id)" type="button" @click="focusManual(item.criterion_id)">검수 결과 적기 →</button>
          </article>
          <template v-if="job.result.missing_environment.length">
            <h4>검수 전에 더 필요한 자료 <HelpTip v-if="client && !archived && current.basisCurrent && current.status === 'OPEN'" label="개발자에게 도움 요청">‘확인 어려움’이나 ‘증빙 대기’로 저장하면 개발자에게 도움을 요청할 수 있어요.</HelpTip></h4>
            <ul aria-label="추가로 확인할 환경과 증빙">
              <li v-for="missing in job.result.missing_environment" :key="missing">{{ missing }}</li>
            </ul>

            <button type="button" @click="focusManual()">직접 검수하기</button>
          </template>
        </template>
      </div>
      <p v-if="current.basisCurrent && !job && !client" class="muted">의뢰인의 검수 안내 요청 대기 중</p>
      <button v-if="current.basisCurrent && !refreshRequired && !busy && !manualBusy" type="button" class="guide-refresh" @click="refreshGuide">안내 새로고침</button>
      </section>
      <div v-show="!guideVisible" ref="manualSection" tabindex="-1" aria-label="계약 항목별 직접 검수">
        <ManualInspection :key="manualRevision" :row="current" :client="client" :archived="archived"
                        :initial-help="current.inspectionId === linkedHelpInspection ? initialHelp : undefined"
                        @updated="inspectionUpdated" @refresh="openInspection" @busy="manualBusy = $event" />
      </div>

      <DataNotice title="검사 기한 관련 법령" v-if="current.basisCurrent && current.status === 'OPEN' && !archived" class="deadline-help">
        <p>거래에 적용되는 법정 기한은 위탁 유형, 목적물 수령일 및 예외를 확인해 별도로 판단해 주세요.</p>
        <a href="https://www.law.go.kr/lsLinkCommonInfo.do?chrClsCd=010202&amp;lsJoLnkSeq=1033916807" target="_blank" rel="noopener noreferrer">국가법령정보센터 하도급법 제9조</a>
      </DataNotice>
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
.guide-step details { overflow-wrap:anywhere; }
.guide-refresh { background: var(--paper); color: var(--accent); border: 1px solid var(--border); }
.team-app .review .review-nav { display:flex; gap:10px; border-bottom:1px solid var(--border); }
.team-app .review .review-nav button { display:inline-flex; align-items:center; gap:7px; font-weight:650; background:none; border:0; color:var(--muted); border-radius:0; padding:12px; }
.team-app .review .review-nav button[aria-pressed=true] { color:var(--ink); box-shadow:inset 0 -3px var(--ink); }
.team-app .review .guide-card { padding:0; border:0; background:white; gap:16px; }
.team-app .review .guide-card .guide-header { align-items:center; }
.team-app .review .guide-card .guide-step { padding:20px 0; border:0; border-top:1px solid var(--border); border-radius:0; gap:15px; }
.team-app .review .guide-step .guide-basis { padding:0; border:0; background:none; gap:10px; }
.team-app .review .guide-step :is(.expected-result,.guide-basis p) { padding:0; background:none; display:grid; grid-template-columns:minmax(110px,25%) minmax(0,1fr); gap:8px; align-items:baseline; }
.team-app .guide-step .guide-basis p strong,.team-app .guide-step .expected-result strong { font-size:14px; color:var(--muted); }
.team-app .review .guide-step .check-steps { list-style:none; display:grid; gap:10px; margin:4px 0; padding:0 0 0 14px; border:0; line-height:1.65; }
.team-app .review .guide-step .check-steps li { margin:0; padding:0; }
.team-app .review .guide-controls { background:#f4f6f9; padding:14px; border:0; border-radius:10px; }
.team-app .review .guide-controls .consent { align-items:center; gap:8px; font-size:14px; }
.team-app .review :deep(.deadline-help) { justify-self:start; font-size:13px; color:var(--muted); }
@media(max-width:550px) { .team-app .review .guide-step :is(.expected-result,.guide-basis p) { grid-template-columns:1fr; gap:4px; } }
.team-app .review .guide-step .inspection-guide-body {
  display:grid; grid-template-columns:repeat(auto-fit,minmax(min(100%,240px),1fr)); gap:16px;
  word-break:keep-all; overflow-wrap:anywhere; line-height:1.7;
}
.team-app .review .guide-step h4 { margin:0; font-size:19px; line-height:1.5; padding:0; background:none; }
.inspection-guide-body > section { display:grid; align-content:start; min-width:0; padding:18px; gap:14px; border-radius:12px; }
.contract-basis { background:#ecf8f1; }
.verification-basis { background:#f4f5f7; }
.guide-instructions { background:#eef4ff; }
.team-app .review .guide-step .inspection-guide-body p { display:grid; grid-template-columns:minmax(0,1fr); gap:5px; padding:0; background:none; margin:0; border:0; line-height:1.7; font-size:15px; }
.team-app .review .guide-step .contract-basis .expected-result strong { color:#23624a; font-size:16px; }
.verification-basis p strong { color:var(--muted); font-size:14px; }
.guide-instructions > strong { display:flex; align-items:center; gap:8px; font-size:16px; color:#244c85; }
.team-app .review .guide-instructions .check-steps { list-style:none; padding:0; margin:0; display:grid; gap:14px; counter-reset: guide-step; }
.team-app .review .guide-instructions .check-steps li { display:grid; grid-template-columns:22px 1fr; align-items:baseline; gap:8px; padding:0; line-height:1.65; }
.team-app .review .guide-instructions .check-steps li::before { counter-increment: guide-step; content:counter(guide-step) "."; color:#365d91; font-weight:700; background:none; position:static; }
</style>

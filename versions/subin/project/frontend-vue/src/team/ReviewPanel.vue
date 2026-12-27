<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref } from 'vue'
import { ListChecks, Sparkles } from 'lucide-vue-next'
import { ApiError, getInspection, getReviewPolicy, latestReview, listInspections, readReview, startReview } from './change-api'
import type { Agreement, Guide, Inspection, Job, Policy } from './change-api'
import { inspectionStatusLabels, labels } from './contract-format'
import ManualInspection from './ManualInspection.vue'

const props = defineProps<{
  workspaceId: string; client: boolean; archived: boolean; initialInspection: string | null
  initialHelp?: string; showCurrent?: boolean; agreement?: Agreement
}>()
const emit = defineEmits<{ inspectionUpdated: [] }>()
const panel = ref<HTMLElement>()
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
const startingGuide = ref(false)
const refreshRequired = ref(false)
const busy = ref(false)
const consent = ref(false)
const info = ref('')
const pending = new AbortController()
let key = ''
let guideGeneration = 0
let activity = 0
onUnmounted(() => {
  guideGeneration++
  pending.abort()
})

async function act(action: () => Promise<void>, onError = '검수 정보를 불러오지 못했어요. 다시 조회해 주세요.') {
  const active = ++activity
  busy.value = true
  info.value = ''
  try { await action() }
  catch { if (!pending.signal.aborted && active === activity) info.value = onError }
  finally {
    if (active === activity) busy.value = false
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

function resetGuide() {
  // A delayed lookup must not overwrite the guide, error, or busy state of a new selection.
  guideGeneration++
  activity++
  busy.value = false
  info.value = ''
  startingGuide.value = false
  refreshRequired.value = false
  job.value = null
  consent.value = false
  key = ''
}

function inspectionUpdated(updated: Inspection) {
  if (updated.inspectionId !== selected.value) return
  resetGuide()
  current.value = updated
  inspections.value = inspections.value.map(item => item.inspectionId === updated.inspectionId ? updated : item)
  if (updated.status !== 'OPEN') emit('inspectionUpdated')
}

function openInspection() {
  manualRevision.value++
  resetGuide()
  current.value = null
  const generation = guideGeneration
  const id = selected.value
  if (!id) return
  return act(async () => {
    const row = await getInspection(id)
    if (pending.signal.aborted || generation !== guideGeneration) return
    if (row.inspectionId !== id || row.workspaceId !== props.workspaceId) throw new ApiError(404, 'RESOURCE_NOT_FOUND')
    current.value = row
    if (row.basisCurrent) {
      const latest = await latestReview(id).catch(() => null)
      if (generation !== guideGeneration || !latest) return
      // Guide history and the inspection are separate GETs. Check both snapshots.
      const basis = { inspectionId: id, deliveryId: row.deliveryId, inspectionVersion: row.rowVersion,
        evidenceEpoch: row.delivery.evidenceEpoch }
      const changed = Object.entries(basis).some(([field, value]) => field in latest && Reflect.get(latest, field) !== value)
      if (!latest.basisCurrent || changed) {
        if (row.status === 'OPEN') invalidateGuide()
        return
      }
      if (latest.job?.status === 'STALE') {
        info.value = '이전 안내의 검수 기준이 바뀌었습니다. 현재 기준으로 새 안내를 요청할 수 있어요.'
      } else if (latest.job) display(row, latest.job)
    }
  })
}

function invalidateGuide() {
  refreshRequired.value = true
  job.value = null
  consent.value = false
  key = ''
  info.value = '검수 기준이 바뀌었습니다. 최신 검수 정보를 불러와 주세요.'
}

function display(row: Inspection, next: Job<Guide>) {
  if (next.status === 'SUCCEEDED') {
    const items = next.result?.guide_items ?? []
    const ids = new Set(items.map(item => item.criterion_id))
    if (!items.length || ids.size !== items.length || ids.size !== row.criteria.length ||
        !row.criteria.every(item => ids.has(item.criterionId)) ||
        !items.every(item => item.source_ids.includes('agreement-' + row.revisionId + '-criterion-' + item.criterion_id))) {
      invalidateGuide()
      return
    }
  }
  if (next.status === 'STALE') {
    invalidateGuide()
    return
  }
  job.value = next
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
    if (fix && /^[1-9][0-9]{0,18}$/.test(fix.correctionId)) {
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
    <h2 id="review-title"><ListChecks :size="22" aria-hidden="true" />계약 기준 검수</h2>
    <p v-if="info" role="alert">{{ info }}</p>
    <p v-if="!inspections.length && !busy && !info">등록된 검수 기록이 없습니다.<template v-if="!archived"> 개발자가 납품본을 제출하고 검수를 요청하면 여기에서 확인할 수 있어요.</template></p>
    <button v-if="!inspections.length && info" type="button" :disabled="busy" @click="act(load)">검수 목록 다시 불러오기</button>
    <div v-if="choices.length" class="inspection-select">
      <label for="review-delivery">검수 납품본</label>
      <select id="review-delivery" v-model="selected" :disabled="startingGuide || manualBusy" @change="openInspection">
        <option value="">납품본 선택</option>
        <option v-for="row in choices" :key="row.inspectionId" :value="row.inspectionId">
          납품 {{ row.delivery.deliveryNo }}차 · 검수 {{ row.attemptNo }}차 · {{ inspectionStatusLabels[row.status] ?? '상태 확인 필요' }}
        </option>
      </select>
    </div>
    <button v-if="cursor" type="button" :disabled="busy || manualBusy" @click="act(() => load(true))">이전 검수 더 보기</button>
    <button v-if="selected && !current && info" type="button" :disabled="busy" @click="openInspection">검수 다시 불러오기</button>
    <button v-if="current && info" type="button" :disabled="busy || manualBusy" @click="openInspection">최신 검수 정보 불러오기</button>
    <template v-if="current">
      <div class="review-overview">
        <div>
          <strong><template v-if="agreement?.revisionId === current.revisionId">확정 계약 v{{ agreement.versionNo }} · </template>납품 {{ current.delivery.deliveryNo }}차 · 검수 {{ current.attemptNo }}차</strong>
        </div>
        <span v-if="current.criteria.length" class="review-progress">
          정상 {{ current.criteria.filter(item => item.result === 'PASS').length }} / {{ current.criteria.length }}개
        </span>
      </div>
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
      <p v-if="!current.basisCurrent">이전 납품본의 검수 기록입니다.</p>
      <div v-else-if="client && !archived && policy && !refreshRequired && current.status === 'OPEN'" class="review-request">
        <div>
          <h3><Sparkles :size="18" aria-hidden="true" />AI 검수 안내</h3>
          <p>계약 항목별로 직접 해 볼 작업과 예상 결과를 확인하세요.</p>
        </div>
        <details><summary>AI 검수 안내 이용 정책</summary><p>{{ policy.content }}</p></details>
        <div class="request-actions">
          <label class="consent"><input v-model="consent" type="checkbox"> AI 검수 안내 이용에 동의합니다.</label>
          <button :disabled="busy || manualBusy || !consent" class="primary" type="button" @click="guide">AI 검수 안내 요청</button>
        </div>
      </div>
      <p v-else-if="client && !archived && !policy && current.status === 'OPEN'">AI 검수 안내를 불러오지 못했어요. 계약 기준으로 직접 검수할 수 있어요.</p>
      <p v-if="startingGuide" role="status">새 검수 안내를 요청하고 있어요.</p>
      <div v-else-if="job" :key="job.aiRunId" :data-review-run="job.aiRunId" class="guide-result" aria-live="polite">
        <p v-if="job.status === 'FAILED'">AI 안내를 완료하지 못했습니다. 계약 기준으로 수동 검수를 진행할 수 있습니다.</p>
        <p v-else-if="job.status !== 'SUCCEEDED' || !job.result">검수 안내를 작성 중입니다.</p>
        <template v-else>
          <h3>AI 검수 절차 초안</h3>
          <p class="guide-state">실행 전 · 합격 판정 전</p>
          <p class="muted">AI는 검수 방법을 제안해요. 실제 결과는 의뢰인이 납품본을 직접 확인한 뒤 ‘직접 검수’에서 기록해요.</p>
          <article v-for="(item, index) in job.result.guide_items" :key="item.criterion_id"
                   :data-review-key="job.aiRunId + '/' + item.criterion_id">
            <h4><span class="sequence">{{ index + 1 }}</span>{{ current.criteria.find(row => row.criterionId === item.criterion_id)?.title || '확인할 항목' }}</h4>
            <ol><li v-for="(step, i) in item.steps" :key="i" class="preserve">{{ step }}</li></ol>
            <p class="expectation"><strong>예상 결과</strong><span class="preserve">{{ item.expected_result }}</span></p>
            <details v-if="item.source_ids.length">
              <summary>근거 번호 확인</summary>
              <small>{{ item.source_ids.join(', ') }}</small>
              <p v-if="item.source_ids.length > excerpts(current, item).length" class="muted">이번 검수 자료와 원문을 대조할 수 없는 근거는 번호만 표시해요.</p>
              <dl class="guide-basis">
                <div v-for="line in excerpts(current, item)" :key="line.source">
                  <dt>{{ line.label }}</dt>
                  <dd :data-review-source="line.source">{{ line.text }}</dd>
                </div>
              </dl>
            </details>
          </article>
          <h4 v-if="job.result.missing_environment.length">추가로 확인할 환경과 증빙</h4>
          <ul v-if="job.result.missing_environment.length" aria-label="추가로 확인할 환경과 증빙">
            <li v-for="missing in job.result.missing_environment" :key="missing">{{ missing }}</li>
          </ul>
        </template>
      </div>
      <ManualInspection :key="manualRevision" :row="current" :client="client" :archived="archived"
                        :initial-help="current.inspectionId === linkedHelpInspection ? initialHelp : undefined"
                        @updated="inspectionUpdated" @refresh="openInspection" @busy="manualBusy = $event" />
    </template>
  </section>
</template>

<style scoped>
.review { min-width: 0; padding: clamp(1rem, 3vw, 1.6rem); margin-top: 1rem;
  background: var(--paper); border: 1px solid var(--border); border-radius: 16px; overflow-wrap: anywhere; }
.review h2, .review-request h3, .guide-result h4 { display: flex; align-items: center; gap: .55rem; margin: 0; }
.review h2 svg, .review-request h3 svg { color: var(--blue); }
.review-overview, .request-actions { display: flex; gap: .75rem; flex-wrap: wrap; align-items: center; justify-content: space-between; }
.review-progress { background: var(--blue-light); color: var(--blue-dark); padding: 6px 12px; border-radius: 8px; font-size: 14px; font-weight: 650; }
.review-overview p, .review-request p, .guide-state, small { margin: .35rem 0 0; color: var(--muted); font-size: 14px; }
.review-request { display: grid; gap: .85rem; padding: 1.15rem; background: var(--soft); border: 1px solid #dbe6fc; border-radius: 12px; }
.review-request h3, .guide-result h3 { font-size: 17px; }
.review .consent { display: flex; flex-direction: row; align-items: center; gap: .55rem; line-height: 1.55; }
.review .consent input { flex: none; width: 18px; height: 18px; padding: 0; margin: 0; accent-color: var(--blue); }
.review > button { align-self: flex-start; }
.guide-result article { margin-top: 1rem; padding-top: 1rem; border-top: 1px solid var(--border); }
.sequence { flex: none; display: grid; place-items: center; min-width: 25px; height: 25px; border-radius: 50%; background: var(--blue-light); color: var(--blue-dark); font-size: 14px; }
.guide-result ol { padding-left: 1.35rem; margin: .8rem 0; line-height: 1.7; }
.expectation { display: flex; gap: .75rem; background: var(--soft); border-radius: 8px; padding: .8rem 1rem; margin: 0 0 .75rem; }
.guide-result .preserve { white-space: pre-wrap; overflow-wrap: anywhere; min-width: 0; }
.expectation strong { flex: none; color: var(--blue-dark); }
.review summary { cursor: pointer; font-size: 14px; font-weight: 600; color: var(--blue-dark); }
.review small { display: block; overflow-wrap: anywhere; }
.guide-basis { margin: .6rem 0 0; }
.guide-basis dt { margin-top: .45rem; font-weight: 650; }
.guide-basis dd { margin: .15rem 0 0; white-space: pre-wrap; overflow-wrap: anywhere; }
@media (max-width: 560px) {
  .expectation { flex-direction: column; gap: .2rem; }
  .review-request { padding: .9rem; }
  .request-actions button { width: 100%; }
}
.inspection-select { display: grid; gap: .5rem; }
select { width: 100%; font: inherit; padding: .6rem; border: 1px solid var(--border); border-radius: 6px; }
.access-link { justify-self: start; }
.deadline-help { font-size: .9rem; }
.deadline-help a { text-decoration: underline; }
</style>

<script setup lang="ts">
import { Columns2 } from 'lucide-vue-next'
import { computed, onUnmounted, ref, watch } from 'vue'
import { api, ApiError, post, write } from './change-api'
import type { Job, Policy } from './change-api'
import { applicationRoute, type Application, type ApplicationSummary, type Posting } from './recruitment'

type Submitted = Pick<ApplicationSummary, 'applicationId' | 'applicantId' | 'applicantNickname' | 'status'>
type Finding = {
  item_id: string; status: 'INCLUDED' | 'EXCLUDED' | 'NEEDS_CONFIRMATION' | 'CONFLICT'
  explanation: string; question: string | null; source_ids: string[]
}
type Analysis = {
  applicationId: string; postingRevisionId: string; applicationRevisionId: string
  applicationVersion: number; basisCurrent: boolean; job: Job<{ findings: Finding[] }> | null
}
type Column = { applicant: Submitted; application?: Application; analysis?: Analysis; error?: string }

const props = defineProps<{ posting: Posting; applications: Submitted[]; canWrite: boolean }>()
const emit = defineEmits<{ inspect: [id: string] }>()
const submitted = computed(() => props.applications.filter(row => row.status === 'SUBMITTED'))
const chosen = ref<string[]>([])
const columns = ref<Column[]>([])
const policy = ref<Policy>()
const consent = ref(false)
const busy = ref(false)
const error = ref('')
const expanded = ref(false)
const controller = new AbortController()
let timer: ReturnType<typeof setTimeout> | undefined
let update: Promise<void> | undefined
let pending: { signature: string; key: string } | undefined

const labels: Record<string, string> = {
  INCLUDED: '포함', EXCLUDED: '명시 제외', NEEDS_CONFIRMATION: '확인 필요', CONFLICT: '조건 충돌',
  DISCUSS: '조건 협의', UNANSWERED: '미기재', PENDING: '분석 대기', RUNNING: '분석 중',
  SUCCEEDED: '분석 완료', FAILED: '분석 실패', STALE: '현재 지원서 확인 필요',
}
function name(app: Submitted) {
  const nickname = app.applicantNickname?.trim()
  if (nickname && submitted.value.filter(row => row.applicantNickname?.trim() === nickname).length === 1) return nickname
  const position = submitted.value.findIndex(row => row.applicationId === app.applicationId)
  return (nickname || '지원자') + (position < 0 ? '' : ' · ' + (position + 1) + '번')
}
const path = (id: string) => '/applications/' + id + '/analyses'
const isPending = (row: Column) => ['PENDING', 'RUNNING'].includes(row.analysis?.job?.status ?? '')
const matchesPosting = (row: Column) => row.application?.postingRevisionId === props.posting.postingRevisionId
const answer = (row: Column, item: string) => matchesPosting(row)
  ? row.application?.answers.find(value => value.itemId === item) : undefined
const current = (row: Column) => row.analysis?.basisCurrent && row.application?.status === 'SUBMITTED' && matchesPosting(row)
  && row.analysis.postingRevisionId === props.posting.postingRevisionId
  && row.analysis.applicationRevisionId === row.application.applicationRevisionId
  && row.analysis.applicationVersion === row.application.rowVersion
const finding = (row: Column, item: string) => current(row) && row.analysis?.job?.status === 'SUCCEEDED'
  ? row.analysis.job.result?.findings.find(value => value.item_id === item) : undefined

// Match the source families emitted by PostingAiScopeBuilder and ComparisonInputBuilder.
// Related records must belong to this revision before showing a requirement title.
function sourceLabel(row: Column, source: string) {
  const app = row.application
  if (!app || !current(row)) return '현재 공고와 지원서를 다시 확인해 주세요.'
  const posting = 'posting-' + props.posting.postingRevisionId + '-'
  const application = 'application-' + app.applicationRevisionId + '-'
  const names: Record<string, string> = {
    [posting + 'title']: '공고 제목', [posting + 'brief']: '공고 설명',
    [posting + 'budget']: '공고 예산', [posting + 'deadline']: '공고 희망 완료일',
    [application + 'plan']: '지원서의 작업 계획', [application + 'costs']: '지원서의 추가 비용 조건',
    [application + 'terms']: '지원서의 견적과 일정',
  }
  if (Object.hasOwn(names, source)) return names[source]
  const item = props.posting.items.find(i => source === posting + 'item-' + i.itemId || source === application + 'item-' + i.itemId)
  if (item) {
    if (source.startsWith(posting)) return '공고 요구사항 · ' + item.title
    if (answer(row, item.itemId)) return '지원서 답변 · ' + item.title
  }
  if (/^clarification-\d+-reply-\d+-(?:question|answer|term|meta)$/.test(source))
    return '지원서에서 주고받은 질문과 답변을 확인해 주세요.'
  return '이 근거는 현재 화면에서 찾을 수 없어요. 지원서 원문을 확인해 주세요.'
}
function operationKey(operation: string, body: unknown) {
  const signature = JSON.stringify([operation, body])
  if (pending?.signature !== signature) pending = { signature, key: crypto.randomUUID() }
  return pending.key
}

function refresh(addedOnly = false) {
  if (update) return update
  const selected = submitted.value.filter(row => chosen.value.includes(row.applicationId))
  update = Promise.all(selected.map(async (applicant): Promise<Column> => {
    const id = applicant.applicationId
    const previous = columns.value.find(col => col.applicant.applicationId === id)
    // A selection change alone cannot start a job. Periodic/server refresh still rechecks grants.
    if (addedOnly && previous && previous.applicant === applicant && current(previous) && !isPending(previous)) return previous
    const opts = { signal: controller.signal }
    const [submission, comparison] = await Promise.allSettled([
      api<Application>('/applications/' + id, opts), api<Analysis>(path(id), opts),
    ])
    if (submission.status !== 'fulfilled' || submission.value.postingId !== props.posting.postingId
      || submission.value.applicationId !== id || submission.value.applicantId !== applicant.applicantId
      || submission.value.status !== 'SUBMITTED') {
      return { applicant, error: '이 공고에서 조회할 수 없는 지원서예요.' }
    }
    const application = submission.value
    if (comparison.status !== 'fulfilled' || comparison.value.applicationId !== id)
      return { applicant, application, error: 'AI 분석 상태를 불러오지 못했어요.' }
    return { applicant, application, analysis: comparison.value }
  })).then(rows => {
    if (!controller.signal.aborted) columns.value = rows.filter(row => chosen.value.includes(row.applicant.applicationId))
  }).finally(() => { update = undefined })
  return update
}

function schedule() {
  clearTimeout(timer)
  if (!expanded.value || controller.signal.aborted) return
  timer = setTimeout(async () => {
    if (!busy.value) await refresh()
    schedule()
  }, columns.value.some(isPending) ? 1300 : 6000)
}

async function act(task: () => Promise<void>) {
  if (busy.value) return
  busy.value = true
  error.value = ''
  try { await task() }
  catch (cause) {
    error.value = cause instanceof ApiError && cause.code === 'STALE_REVISION'
      ? '공고 또는 지원서가 바뀌었어요. 최신 내용을 다시 확인해 주세요.' : '요청 상태를 확인하지 못했어요. 기존 지원서는 계속 확인할 수 있어요.'
  } finally {
    if (expanded.value && !controller.signal.aborted) await refresh()
    busy.value = false
    schedule()
  }
}

function toggle() {
  expanded.value = !expanded.value
  if (!expanded.value) { consent.value = false; clearTimeout(timer); return }
  if (!chosen.value.length) chosen.value = submitted.value.slice(0, 2).map(row => row.applicationId)
  void act(async () => {
    if (props.canWrite) policy.value = await api<Policy>('/ai-comparison-policy', { signal: controller.signal })
  })
}

function start(row: Column) {
  if (!props.canWrite || !consent.value || !policy.value || !row.application || !current(row) || isPending(row)) return
  const app = row.application
  const body = { expectedVersion: app.rowVersion, postingRevisionId: app.postingRevisionId,
    applicationRevisionId: app.applicationRevisionId, allowAiUse: true, consentVersion: policy.value.version }
  const url = path(app.applicationId)
  void act(async () => {
    await post(url, body, operationKey(url, body))
    pending = undefined
    consent.value = false
  })
}

function revoke(row: Column) {
  const job = row.analysis?.job
  if (!job) return
  void act(async () => {
    await write('DELETE', '/ai-runs/' + job.aiRunId + '/consent', undefined, operationKey('revoke', job.aiRunId))
    pending = undefined
  })
}

watch(() => [props.posting.postingRevisionId, props.applications], async () => {
  consent.value = false
  columns.value = []
  if (update) await update
  if (expanded.value && !busy.value) await refresh()
}, { deep: true })

watch(chosen, async () => {
  if (!expanded.value || busy.value) return
  consent.value = false
  if (update) await update
  await refresh(true)
  schedule()
})
onUnmounted(() => { controller.abort(); clearTimeout(timer) })
</script>

<template>
  <section v-if="submitted.length" class="account-panel comparison" aria-label="제출 제안 비교">
    <div class="compare-title"><h2><Columns2 :size="20" aria-hidden="true"/>제출 제안 비교</h2>
    <button type="button" class="button" :aria-expanded="expanded" @click="toggle">{{ expanded ? '비교 닫기' : '제출 제안 비교 열기' }}</button></div>
    <template v-if="expanded">
      <p v-if="error" role="alert">{{ error }}</p>
      <fieldset class="fields compare-options" :disabled="busy">
        <legend>비교할 제출 제안</legend>
        <label v-for="app in submitted" :key="app.applicationId" class="account-check">
          <input v-model="chosen" type="checkbox" :value="app.applicationId"> {{ name(app) }} 제안
        </label>
      </fieldset>
      <template v-if="canWrite && policy">
        <details><summary>AI 제안 분석 안내</summary><p>{{ policy.content }}</p></details>
        <label class="account-check"><input v-model="consent" type="checkbox"> 선택한 제안의 분석 요청에 동의합니다.</label>
      </template>
      <p v-if="columns.length" class="muted">‘미기재’는 답변이 비어 있다는 뜻이에요. 개발자가 작업에서 빼겠다고 밝힌 항목은 ‘명시 제외’로 표시해요. <span class="swipe-hint">표를 옆으로 밀어 다른 제안을 확인할 수 있어요.</span></p>
      <div v-if="columns.length" class="matrix" role="region" tabindex="0" aria-label="공고 요구사항별 제안 비교표">
        <table>
          <thead><tr><th scope="col">공고 요구사항</th><th v-for="row in columns" :key="row.applicant.applicationId" scope="col">
            {{ name(row.applicant) }}
            <template v-if="row.application">
              <p>{{ applicationRoute(row.application.route) }}</p>
              <p>{{ row.application.quoteAmountWon.toLocaleString('ko-KR') }}원 · {{ row.application.durationDays }}일</p>
              <p>추가 비용 조건 · {{ row.application.additionalCosts || '미기재' }}</p>
              <button class="button" type="button" :disabled="busy" @click="emit('inspect', row.application.applicationId)">지원서 원문 열기</button>
              <p v-if="row.error" role="status">{{ row.error }}</p>
              <p v-else-if="!current(row)" role="status">공고나 지원서가 바뀌었어요. 최신 지원서 원문을 확인해 주세요.</p>
              <p v-else-if="row.analysis?.job" role="status">{{ labels[row.analysis.job.status] }}<span v-if="row.analysis.job.error"> · 분석 결과를 불러올 수 없어요. 지원서 원문을 확인하거나 다시 분석해 주세요.</span></p>
              <button v-if="canWrite && current(row) && !isPending(row)" class="button primary" type="button" :disabled="busy || !consent || !policy" @click="start(row)">
                {{ row.analysis?.job ? '다시 분석' : '제안 분석 요청' }}
              </button>
              <button v-if="current(row) && row.analysis?.job && row.analysis.job.status !== 'STALE'" class="button" type="button" :disabled="busy" @click="revoke(row)">이 분석 동의 철회</button>
            </template>
            <p v-else role="status">{{ row.error }}</p>
          </th></tr></thead>
          <tbody><tr v-for="item in posting.items" :key="item.itemId">
            <th scope="row">{{ item.title }}<small>{{ item.text }}</small></th>
            <td v-for="row in columns" :key="row.applicant.applicationId">
              <span class="cell-link" aria-hidden="true">{{ item.title }} · {{ name(row.applicant) }}</span>
              <template v-if="row.application && matchesPosting(row)">
                <p><strong>제안 원문</strong> {{ answer(row, item.itemId)?.text || '미기재' }}</p>
                <p v-if="answer(row, item.itemId)"><small>제출자가 표시한 범위 · {{ labels[answer(row, item.itemId)!.state] }}</small></p>
                <template v-if="finding(row, item.itemId)">
                  <strong :data-result="finding(row, item.itemId)!.status">{{ labels[finding(row, item.itemId)!.status] }}</strong>
                  <p>{{ finding(row, item.itemId)!.explanation }}</p>
                  <p v-if="finding(row, item.itemId)!.question"><strong>확인 질문</strong> {{ finding(row, item.itemId)!.question }}</p>
                  <details v-if="finding(row, item.itemId)!.source_ids.length">
                    <summary>참고한 근거</summary>
                    <p v-for="source in finding(row, item.itemId)!.source_ids" :key="source">{{ sourceLabel(row, source) }}</p>
                  </details>
                </template>
                <p v-else-if="current(row) && row.analysis?.job?.status === 'SUCCEEDED'" class="muted">이 항목에는 AI 분석 결과가 없어요. 공고와 지원서 원문을 직접 비교해 주세요.</p>
              </template>
              <p v-else-if="row.application">이전 공고에 제출한 지원서라 현재 요구사항과 비교할 수 없어요.</p>
              <p v-else>지원서를 불러오지 못했어요.</p>
            </td>
          </tr></tbody>
        </table>
      </div>
      <p v-else role="status">{{ busy ? '지원서를 불러오고 있어요.' : '비교할 제안을 선택해 주세요.' }}</p>
    </template>
  </section>
</template>

<style scoped>
.comparison { min-width: 0; }
.comparison .button { height: auto; white-space: normal; margin-block: .25rem; }
.matrix { max-width: 100%; overflow: auto; }
.matrix table { width: 100%; table-layout: auto; border-collapse: collapse; }
.matrix :is(th, td) { min-width: 12rem; padding: .75rem; border: 1px solid var(--border); vertical-align: top; text-align: left; overflow-wrap: anywhere; }
.matrix :is(thead, th[scope=row]) { background: var(--paper); }
.matrix small { display: block; font-weight: normal; }
.matrix p { margin: .25rem 0; white-space: pre-wrap; }
[data-result] { display: inline-block; color: var(--blue-dark); margin-block-start: .45rem; }
[data-result=CONFLICT] { color: #982a24; }
.compare-title, .compare-title h2 { display:flex; flex-wrap:wrap; align-items:center; gap:8px; }
.compare-title { justify-content:space-between; }
.compare-title svg { color:var(--blue); }
.comparison .compare-options { flex-direction:row; flex-wrap:wrap; gap:10px 18px; padding:14px; border:1px solid var(--line); border-radius:9px; }
.compare-options legend { font-size:14px; font-weight:650; padding:0 5px; }
.matrix table { border-collapse:separate; border-spacing:0; border:1px solid var(--line); border-radius:10px; overflow:clip; }
.matrix :is(th,td) { border:0; border-bottom:1px solid var(--border); padding:16px; }
.matrix tr > *+* { border-left:1px solid var(--border); }
.matrix thead th { background:#eff4ff; }
.matrix th:first-child { min-width:155px; max-width:230px; background:#f5f8fc; position:sticky; left:0; z-index:1; }
.matrix th small { margin-top:5px; }
.matrix td { min-width:240px; }
.matrix .button { margin:6px 6px 0 0; padding:8px 10px; min-height:44px; font-size:14px; }
.matrix [data-result] { font-size:13px; padding:3px 8px; border-radius:6px; background:#e8f1ff; }
.matrix [data-result=INCLUDED] { background:#e6f5f0; color:#17674f; }
.matrix [data-result=EXCLUDED] { background:#edf0f7; color:#47526a; }
.matrix [data-result=NEEDS_CONFIRMATION] { background:#fff1d9; color:#884911; }
.matrix [data-result=CONFLICT] { background:#ffedec; color:#9d302d; }
.swipe-hint { display:none; color:var(--blue-dark); font-weight:650; }
@media(max-width:800px) {
 .swipe-hint { display:inline; }
 .matrix :is(th,td) { padding:12px; font-size:14px; }
 .matrix th:first-child { min-width:104px; width:104px; }
 .matrix td { min-width:188px; }
}
.cell-link { display:none; }
@media(max-width:800px) { .cell-link { display:block; font-size:13px; color:var(--blue-dark); font-weight:700; margin:0 0 8px; overflow-wrap:anywhere; } }
/* At phone widths, each requirement and the competing offers share one column. */
@media(max-width:640px) {
  .swipe-hint { display:none; }
  .matrix table, .matrix thead, .matrix tbody, .matrix tr,
  .matrix tr > :is(th,td), .matrix tr > th:first-child {
    display:block; width:100%; min-width:0; max-width:none; position:static;
  }
  .matrix tr > *+* { border-left:none; }
  .matrix thead tr > th:first-child { display:none; }
  .matrix tbody tr > th:first-child { background:#e6efff; color:var(--ink); }
  .matrix th small { color:var(--reading); line-height:1.6; }
  .matrix :is(th, td) { white-space:normal; overflow-wrap:anywhere; }
  .matrix .button { max-width:100%; }
  .cell-link { font-size:14px; }
}
</style>

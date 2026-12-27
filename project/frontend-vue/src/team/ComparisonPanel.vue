<script setup lang="ts">
import { displayName, displayText } from "./display-label"
import HelpTip from "./HelpTip.vue"
import DataNotice from './DataNotice.vue'
import { computed, nextTick, onUnmounted, ref, watch } from 'vue'
import { api, ApiError, post, write } from './change-api'
import type { Job, Policy } from './change-api'
import { comparisonReason, scopeOnly } from './application-review'
import { threads } from './recruitment'
import type { Application, ApplicationSummary, Posting, Thread } from './recruitment'

type Submitted = Pick<ApplicationSummary, 'applicationId' | 'applicantId' | 'applicantNickname' | 'status'>
type Finding = {
  item_id: string; status: 'INCLUDED' | 'EXCLUDED' | 'NEEDS_CONFIRMATION' | 'CONFLICT'
  explanation: string; question: string | null
}
type Analysis = {
  applicationId: string; postingRevisionId: string; applicationRevisionId: string
  applicationVersion: number; basisCurrent: boolean
  job: (Job<{ findings: Finding[] }> & { error: { code: string; message?: string } | null }) | null
}
type Column = { applicant: Submitted; application?: Application; replies?: Thread[]; analysis?: Analysis; error?: string }

const props = defineProps<{ posting: Posting; applications: Submitted[]; canWrite: boolean }>()
const emit = defineEmits<{ inspect: [id: string]; clarify: [applicationId: string, applicationRevisionId: string, postingRevisionId: string, itemId: string, question: string] }>()
const submitted = computed(() => props.applications.filter(row => row.status === 'SUBMITTED'))
const chosen = ref<string[]>([])
const columns = ref<Column[]>([])
const policy = ref<Policy>()
const consent = ref(false)
const busy = ref(false)
const error = ref('')
const expanded = defineModel<boolean>('expanded', { default: false })
const controller = new AbortController()
let timer: ReturnType<typeof setTimeout> | undefined
let update: Promise<void> | undefined
let pending: { signature: string; key: string } | undefined

const labels: Record<string, string> = {
  INCLUDED: '포함', EXCLUDED: '명시 제외', NEEDS_CONFIRMATION: '확인 필요', CONFLICT: '조건 충돌',
  DISCUSS: '조건 협의', UNANSWERED: '미기재', PENDING: '분석 대기', RUNNING: '분석 중',
  SUCCEEDED: '분석 완료', FAILED: '분석 실패', STALE: '현재 지원서 확인 필요',
}
const name = (applicant: Submitted) => applicant.applicantNickname || '개발자 #' + applicant.applicantId
const scopeLabels = { KNOWN: '정해짐', UNDECIDED: '미정', EXCLUDED: '제외' }
const path = (id: string) => '/applications/' + id + '/analyses'
const isPending = (row: Column) => ['PENDING', 'RUNNING'].includes(row.analysis?.job?.status ?? '')
const matchesPosting = (row: Column) => row.application?.postingRevisionId === props.posting.postingRevisionId
const answer = (row: Column, item: string) => matchesPosting(row)
  ? row.application?.answers.find(value => value.itemId === item) : undefined
const current = (row: Column) => row.analysis?.basisCurrent && row.analysis.applicationId === row.application?.applicationId && row.application?.status === 'SUBMITTED' && matchesPosting(row)
  && row.analysis.postingRevisionId === props.posting.postingRevisionId
  && row.analysis.applicationRevisionId === row.application.applicationRevisionId
  && row.analysis.applicationVersion === row.application.rowVersion
const finding = (row: Column, item: string) => current(row) && row.analysis?.job?.status === 'SUCCEEDED'
  ? row.analysis.job.result?.findings.find(value => value.item_id === item) : undefined

function repliesFor(row: Column, itemId: string) {
  return row.replies?.filter(t => t.itemId === itemId && t.basisCurrent && t.status === 'ANSWERED' && t.latestReply) ?? []
}

const comparable = computed(() => columns.value.filter(row => row.application && matchesPosting(row)))
const spread = computed(() => {
  if (!comparable.value.length) return { amount: 0, days: 0, lowest: null, shortest: null }
  const quotes = comparable.value.map(row => row.application!.quoteAmountWon)
  const periods = comparable.value.map(row => row.application!.durationDays)
  return {
    amount: Math.max(...quotes) - Math.min(...quotes),
    days: Math.max(...periods) - Math.min(...periods),
    lowest: Math.min(...quotes), shortest: Math.min(...periods),
  }
})
const differences = computed(() => props.posting.items.map(item => {
  const replies = comparable.value.map(row => answer(row,item.itemId))
  const scope = new Set(replies.map(r => r?.state ?? 'UNANSWERED')).size > 1
  const text = new Set(replies.map(r => scopeOnly(r) ? '' : r?.text?.trim() ?? '')).size > 1
  const check = comparable.value.some(row => {
    const result = finding(row,item.itemId)
    return result && (result.question || result.status === 'CONFLICT' || result.status === 'NEEDS_CONFIRMATION')
  })
  const missing = replies.filter(r => !r || r.state === 'UNANSWERED').length
  return { item, scope, text, check, missing }
}).sort((a, b) => Number(b.scope) - Number(a.scope)
  || Number(b.check) - Number(a.check)
  || Number(b.text) - Number(a.text)))
const missingCount = computed(() => differences.value.filter(d => d.missing).length)
function operationKey(operation: string, body: unknown) {
  const signature = JSON.stringify([operation, body])
  if (pending?.signature !== signature) pending = { signature, key: crypto.randomUUID() }
  return pending.key
}

function refresh() {
  if (update) return update
  const selected = submitted.value.filter(row => chosen.value.includes(row.applicationId))
  update = Promise.all(selected.map(async (applicant): Promise<Column> => {
    const id = applicant.applicationId
    const opts = { signal: controller.signal }
    const [submission, comparison, discussions] = await Promise.allSettled([
      api<Application>('/applications/' + id, opts), api<Analysis>(path(id), opts), threads(id),
    ])
    if (submission.status !== 'fulfilled' || submission.value.postingId !== props.posting.postingId
      || submission.value.applicationId !== id || submission.value.applicantId !== applicant.applicantId
      || submission.value.status !== 'SUBMITTED') {
      return { applicant, error: '이 공고에서는 해당 지원서를 볼 수 없어요.' }
    }
    const application = submission.value
    const replies = discussions.status === 'fulfilled' ? discussions.value : undefined
    if (comparison.status !== 'fulfilled' || comparison.value.applicationId !== id)
      return { applicant, application, replies, error: 'AI 분석 상태를 불러오지 못했어요.' }
    return { applicant, application, replies, analysis: comparison.value }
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
    const code = cause instanceof ApiError ? cause.code : ''
    if (code === 'AI_SERVICE_NOT_CONFIGURED') error.value = '지금은 AI 비교를 이용할 수 없어요. 지원서는 직접 확인할 수 있어요.'
    else if (code === 'STALE_REVISION') error.value = '공고 또는 지원서가 바뀌었어요. 최신 내용을 다시 확인해 주세요.'
    else error.value = '요청 상태를 확인하지 못했어요. 기존 지원서는 계속 확인할 수 있어요.'
  } finally {
    if (expanded.value && !controller.signal.aborted) await refresh()
    busy.value = false
    schedule()
  }
}

function toggle() {
  if (expanded.value) { leaveComparison(); return }
  expanded.value = true
  if (!chosen.value.length) chosen.value = submitted.value.slice(0, 2).map(row => row.applicationId)
  void act(async () => {
    await nextTick()
    if (props.canWrite && !policy.value) policy.value = await api<Policy>('/ai-comparison-policy', { signal: controller.signal })
  })
}

function leaveComparison() {
  clearTimeout(timer)
  expanded.value = false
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

watch(chosen, async () => {
  if (!expanded.value || busy.value) return
  if (update) await update
  await refresh()
  schedule()
})
onUnmounted(() => { controller.abort(); clearTimeout(timer) })
</script>

<template>
  <section class="account-panel comparison" aria-label="받은 지원서">
    <div class="compare-header">
      <h2>받은 지원서 <span class="badge">{{ applications.length }}건</span></h2>
      <button v-if="submitted.length" type="button" class="button" :aria-expanded="expanded" @click="toggle">{{ expanded ? '비교 마치기' : '지원자 비교' }}</button>
    </div>
    <template v-if="expanded">

      <p v-if="error" role="alert">{{ error }}</p>
      <fieldset class="people" :disabled="busy">
        <legend><HelpTip label="지원자 비교"><template #anchor>비교할 지원자</template>이 공고에 들어온 지원서를 비교해 보세요. AI가 빠진 조건이나 공고와 다른 점을 찾아요.</HelpTip></legend>
        <label v-for="app in submitted" :key="app.applicationId" class="account-check">
          <input v-model="chosen" type="checkbox" :value="app.applicationId"> {{ displayName(name(app)) }}
        </label>
      </fieldset>
      <div v-if="policy" class="compare-policy">
        <DataNotice title="AI 제안 분석 안내">{{ policy.content }}</DataNotice>
        <label class="account-check"><input v-model="consent" type="checkbox"> AI가 공고와 지원서를 대조해 누락·충돌을 찾는 데 동의합니다.</label>
      </div>
      <div v-if="columns.length" class="comparison-body">
        <dl v-if="comparable.length > 1" class="gap-summary" :class="{ 'has-missing': missingCount }">
          <div><dt>견적 차이</dt><dd>{{ spread.amount ? spread.amount.toLocaleString('ko-KR') + '원' : '동일' }}</dd></div>
          <div><dt>기간 차이</dt><dd>{{ spread.days ? spread.days + '일' : '동일' }}</dd></div>
          <div><dt>범위 차이</dt><dd>{{ differences.filter(d => d.scope && !d.missing).length }}개</dd></div>
          <div v-if="missingCount"><dt>답변이 빈 항목</dt><dd>{{ missingCount }}개</dd></div>
        </dl>
        <div class="compare-grid">
          <article v-for="row in columns" :key="row.applicant.applicationId">
            <h3>{{ displayName(name(row.applicant)) }}</h3>
            <template v-if="row.application">
              <div class="terms">
                <div><small>견적</small>{{ row.application.quoteAmountWon.toLocaleString('ko-KR') }}원 <span v-if="matchesPosting(row) && spread.amount > 0 && row.application.quoteAmountWon === spread.lowest" class="advantage">최저 견적</span></div>
                <div><small>기간</small>{{ row.application.durationDays }}일 <span v-if="matchesPosting(row) && spread.days > 0 && row.application.durationDays === spread.shortest" class="advantage">최단 기간</span></div>
              </div>
              <button class="text-link" type="button" :disabled="busy" @click="leaveComparison(); emit('inspect', row.application.applicationId)">지원서 보기 →</button>
              <div class="compare-tools">
              <p v-if="row.error" role="status">{{ row.error }}</p>
              <p v-else-if="!current(row)" role="status">지금 공고와 다시 비교해 주세요.</p>
              <p v-else-if="row.analysis?.job" class="analysis-state" role="status">AI {{ labels[row.analysis.job.status] }}<span v-if="row.analysis.job.error"> · {{ row.analysis.job.error.message }}</span></p>
              <button v-if="canWrite && current(row) && !isPending(row)" class="button primary" type="button" :disabled="busy || !consent || !policy" @click="start(row)">
                {{ row.analysis?.job ? '다시 분석' : '제안 분석 요청' }}
              </button>
              <button v-if="current(row) && row.analysis?.job && row.analysis.job.status !== 'STALE'" class="button" type="button" :disabled="busy" @click="revoke(row)">동의 철회</button>
              </div>
            </template>
            <p v-else role="status">{{ row.error }}</p>
          </article>
        </div>
        <section v-for="{ item, scope, text, check, missing } in differences" :key="item.itemId" class="compare-item">
          <h3>{{ displayText(item.title) }} <span v-if="comparable.length > 1" :class="scope ? 'attention' : 'difference'">{{ missing === comparable.length ? '모두 미기재' : missing ? missing + '명 미기재' : scope ? '범위 다름' : text ? '제안 다름' : '동일' }}</span>
            <span v-if="check" class="attention">AI 확인 필요</span>
            <span v-if="item.state !== 'KNOWN'" class="difference">{{ scopeLabels[item.state] }}</span></h3>
          <details v-if="item.text"><summary>공고 내용</summary><p>{{ item.text }}</p></details>
          <div class="compare-grid">
            <article v-for="row in columns" :key="row.applicant.applicationId">
              <strong>{{ displayName(name(row.applicant)) }}</strong>
              <template v-if="row.application && matchesPosting(row)">
                <span :data-state="answer(row, item.itemId)?.state ?? 'UNANSWERED'" class="answer-state"><small>지원서</small> {{ labels[answer(row, item.itemId)?.state ?? 'UNANSWERED'] }}</span>
                <details v-if="!scopeOnly(answer(row,item.itemId)) && answer(row,item.itemId)?.text && answer(row,item.itemId)?.text !== item.text" class="answer-body">
                  <summary>제안 내용</summary><p>{{ answer(row, item.itemId)?.text }}</p>
                </details>
                <section v-for="thread in repliesFor(row, item.itemId)" :key="thread.threadId" class="reply-detail">
                  <strong>협의 답변 · 제안 조건</strong>
                  <p>{{ thread.latestReply!.answer }}</p>
                  <p v-if="thread.latestReply!.proposedTerm && thread.latestReply!.proposedTerm !== thread.latestReply!.answer">
                    제안 조건 · {{ thread.latestReply!.proposedTerm }}
                  </p>
                  <small><template v-if="!thread.latestReply!.additionalAmountWon && !thread.latestReply!.additionalDays">추가 비용과 기간 없음</template>
                    <template v-else>추가 금액 {{ thread.latestReply!.additionalAmountWon.toLocaleString('ko-KR') }}원 · 추가 기간 {{ thread.latestReply!.additionalDays }}일</template></small>
                </section>
                <p v-if="!row.replies" class="muted">협의 답변을 불러오지 못했어요. 지원서에서 확인해 주세요.</p>
                <div v-if="finding(row, item.itemId)" class="ai-finding">
                  <strong :data-result="finding(row, item.itemId)!.status"><small>AI 분석</small> {{ item.state === 'EXCLUDED' && finding(row,item.itemId)!.status === 'EXCLUDED' && (answer(row,item.itemId)?.state ?? 'UNANSWERED') === 'UNANSWERED' ? '공고에서 제외 · 지원자 답변 없음' : labels[finding(row, item.itemId)!.status] }}</strong>
                  <details v-if="finding(row,item.itemId)!.explanation"><summary>분석 근거</summary><p>{{ displayText(comparisonReason(finding(row, item.itemId)!.explanation, answer(row, item.itemId))) }}</p></details>
                  <p v-if="repliesFor(row, item.itemId).length">지원서와 협의 답변을 함께 확인하고 계약에 넣을 조건을 선택해 주세요.</p>
                  <p v-else-if="finding(row, item.itemId)!.question"><strong>확인 질문</strong> {{ finding(row, item.itemId)!.question }}</p>
                  <button v-if="canWrite && row.application && !repliesFor(row, item.itemId).length && finding(row, item.itemId)!.question" type="button" class="button" :disabled="busy"
                    @click="leaveComparison(); emit('clarify', row.application.applicationId, row.application.applicationRevisionId, row.application.postingRevisionId, item.itemId, finding(row, item.itemId)!.question!)">이 질문으로 조건 협의</button>
                </div>
              </template>
              <p v-else-if="row.application">이전 공고에 제출한 지원서</p>
              <p v-else>{{ row.error }}</p>
            </article>
          </div>
        </section>
      </div>
      <p v-else role="status">{{ busy || chosen.length ? '지원서를 불러오는 중…' : '비교할 지원자를 선택해 주세요.' }}</p>
    </template>
  </section>
</template>

<style scoped>
.reply-detail { background: var(--soft); padding: 12px 14px; border-radius: 10px; display: grid; gap: 6px; }
.reply-detail p { margin: 0; white-space: pre-wrap; overflow-wrap: anywhere; line-height: 1.6; }
.comparison { min-width: 0; }
.compare-header { display:flex; align-items:center; flex-wrap:wrap; justify-content:space-between; gap:8px; }
.compare-header h2 { margin:0; }
.comparison .button { height: auto; white-space: normal; margin-block: .25rem; }
.people { display:flex; flex-wrap:wrap; gap:8px; border:0; padding:0; margin:0; }
.people legend { font-weight:700; margin-bottom:8px; }
.people label { padding:8px 12px; border-radius:10px; border:1px solid var(--border); cursor:pointer; }
.people label:has(:checked) { background:var(--soft); border-color:currentColor; }
.compare-grid { display:grid; grid-template-columns:repeat(auto-fit,minmax(min(100%,17rem),1fr)); gap:12px; margin-top:16px; }
.compare-grid article { min-width:0; padding:18px; border-radius:14px; background:var(--soft); }
.comparison-body { overflow-wrap:anywhere; }
.comparison-body p { margin:8px 0; white-space:pre-wrap; }
.comparison-body h3 { margin:0; font-size:1.1rem; }
.terms { font-size:1.2rem; font-weight:750; font-variant-numeric:tabular-nums; }
.compare-item { margin-top:22px; padding-top:22px; border-top:1px solid var(--border); }
.compare-item .badge { margin-left:6px; }
[data-result] { display: inline-block; color: var(--blue-dark); margin-block-start: .45rem; }
[data-result=CONFLICT] { color: #982a24; }
.compare-intro { color:var(--muted); margin:0; }
.compare-policy,.compare-tools { display:flex; gap:8px 14px; flex-wrap:wrap; align-items:center; }
.compare-policy { font-size:14px; }
.compare-tools { padding-top:12px; margin-top:14px; border-top:1px solid var(--border); }
.team-app .compare-tools button { min-height:34px; padding:6px 10px; font-size:13px; margin:0; }

.compare-grid article { background:white; border:1px solid var(--border); }
.comparison-body > .compare-grid article { background:#f6f8fb; }
.comparison-body .terms { margin:13px 0; }

.gap-summary { display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:12px; margin:0; padding:18px; color:white; background:#222b38; border-radius:12px; }
@media(min-width:581px) { .gap-summary.has-missing { grid-template-columns:repeat(4,minmax(0,1fr)); } }
.gap-summary dt { color:#dae2ec; font-size:14px; }
.gap-summary dd { margin:6px 0 0; font-size:21px; font-weight:700; }
.comparison-body .terms { display:grid; gap:5px; font-size:19px; }
.terms div { display:flex; gap:8px; align-items:center; flex-wrap:wrap; }
.terms div + div { font-size:16px; font-weight:550; }
.team-app .comparison-body .compare-item article { background:#f7f9fb; border:0; }
@media(max-width:580px) { .gap-summary { grid-template-columns:1fr; gap:10px; } .gap-summary div { display:flex; align-items:center; justify-content:space-between; } .gap-summary dd { font-size:17px; margin:0; } }
.comparison-body .terms { display:grid; gap:10px; margin:18px 0; }
.comparison-body .terms div { display:grid; grid-template-columns:36px minmax(0,1fr) auto; gap:2px 8px; min-height:30px; font-size:17px; font-weight:650; }
.terms small, .compare-item small { font-size:14px; color:var(--muted); font-weight:500; }
.advantage { justify-self:end; color:var(--muted); font-size:12px; font-weight:500; }
.analysis-state { color:var(--muted); margin:0 auto 0 0; font-size:13px; }
.compare-item h3 { display:flex; align-items:center; flex-wrap:wrap; gap:8px 14px; }
.difference,.attention { font-size:14px; font-weight:550; color:var(--muted); }
.attention { color:#924506; }
.comparison-body .compare-grid { gap:0 16px; }
.comparison-body .compare-grid > article { display:grid; grid-row:span 4; grid-template-rows:subgrid; align-items:start; padding:18px; margin-bottom:14px; }
.comparison-body > .compare-grid article > button { justify-self:start; }
.comparison-body .compare-tools { align-self:end; }
.comparison-body .compare-item { padding-top:28px; margin-top:14px; }
.compare-item article > strong { margin-bottom:14px; }
.compare-item .answer-state, .compare-item .ai-finding strong[data-result] { display:grid; grid-template-columns:58px 1fr; align-items:baseline; gap:8px; font-size:15px; font-weight:650; color:var(--ink); margin:0; }
.compare-item .ai-finding { grid-row:4; border-top:1px solid var(--border); padding-top:14px; margin-top:14px; }
.compare-item .ai-finding strong:is([data-result=CONFLICT],[data-result=NEEDS_CONFIRMATION]) { color:#924506; }
.comparison-body .compare-item article p { font-size:15px; line-height:1.65; margin:8px 0 0; }
.compare-item .ai-finding button { margin-top:14px; }
@supports not (grid-template-rows:subgrid) { .comparison-body .compare-grid > article { display:block; } }
.comparison-body .compare-grid { grid-template-columns:repeat(auto-fit,minmax(min(100%,15rem),1fr)); }
.compare-item summary { cursor:pointer; color:#52637a; font-size:14px; margin-top:10px; }
.compare-item .attention,.comparison-body .advantage { font-size:13px; font-weight:650; padding:3px 8px; border-radius:6px; background:#fff3dd; }
.comparison-body .advantage { color:#176047; background:#e2f5ec; }
.compare-item .answer-state[data-state=INCLUDED] { color:#176047; }
.compare-item .answer-state[data-state=EXCLUDED] { color:#9f332e; }
.compare-item .answer-state[data-state=DISCUSS] { color:#924506; }
.compare-item .answer-body { grid-row:3; }
@media(max-width:580px) { .comparison-body .terms div { grid-template-columns:32px minmax(0,1fr); } .comparison-body .advantage { grid-column:2; justify-self:start; } }
</style>

<script setup lang="ts">
import { computed, onUnmounted, ref, watch } from 'vue'
import { api, ApiError, post, write } from './change-api'
import type { Job, Policy } from './change-api'
import type { Application, ApplicationSummary, Posting } from './recruitment'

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
type Column = { applicant: Submitted; application?: Application; analysis?: Analysis; error?: string }

const props = defineProps<{ posting: Posting; applications: Submitted[]; canWrite: boolean }>()
const emit = defineEmits<{ inspect: [id: string]; clarify: [applicationId: string, applicationRevisionId: string, postingRevisionId: string, itemId: string, question: string] }>()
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
const name = (applicant: Submitted) => applicant.applicantNickname || '개발자 #' + applicant.applicantId
const scopeLabels = { KNOWN: '정해짐', UNDECIDED: '미정', EXCLUDED: '제외' }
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
  if (!expanded.value) { clearTimeout(timer); return }
  if (!chosen.value.length) chosen.value = submitted.value.slice(0, 2).map(row => row.applicationId)
  void act(async () => {
    if (props.canWrite && !policy.value) policy.value = await api<Policy>('/ai-comparison-policy', { signal: controller.signal })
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

watch(chosen, async () => {
  if (!expanded.value || busy.value) return
  if (update) await update
  await refresh()
  schedule()
})
onUnmounted(() => { controller.abort(); clearTimeout(timer) })
</script>

<template>
  <section v-if="submitted.length" class="account-panel comparison" aria-label="제출 제안 비교">
    <button type="button" class="button" :aria-expanded="expanded" @click="toggle">{{ expanded ? '비교 닫기' : '제출 제안 비교 열기' }}</button>
    <template v-if="expanded">
      <p v-if="error" role="alert">{{ error }}</p>
      <fieldset class="fields" :disabled="busy">
        <legend>비교할 제출 제안</legend>
        <label v-for="app in submitted" :key="app.applicationId" class="account-check">
          <input v-model="chosen" type="checkbox" :value="app.applicationId"> {{ name(app) }} 제안
        </label>
      </fieldset>
      <template v-if="policy">
        <details><summary>AI 제안 분석 안내</summary><p>{{ policy.content }}</p></details>
        <label class="account-check"><input v-model="consent" type="checkbox"> 선택한 제안의 분석 요청에 동의합니다.</label>
      </template>
      <div v-if="columns.length" class="matrix" tabindex="0" aria-label="공고 요구사항별 제안 비교표">
        <table>
          <thead><tr><th scope="col">공고 요구사항</th><th v-for="row in columns" :key="row.applicant.applicationId" scope="col">
            {{ name(row.applicant) }}
            <template v-if="row.application">
              <p>{{ row.application.quoteAmountWon.toLocaleString('ko-KR') }}원 · {{ row.application.durationDays }}일</p>
              <button class="button" type="button" :disabled="busy" @click="emit('inspect', row.application.applicationId)">지원서 원문 열기</button>
              <p v-if="row.error" role="status">{{ row.error }}</p>
              <p v-else-if="!current(row)" role="status">현재 공고와 다시 대조해 주세요.</p>
              <p v-else-if="row.analysis?.job" role="status">{{ labels[row.analysis.job.status] }}<span v-if="row.analysis.job.error"> · {{ row.analysis.job.error.message }}</span></p>
              <button v-if="canWrite && current(row) && !isPending(row)" class="button primary" type="button" :disabled="busy || !consent || !policy" @click="start(row)">
                {{ row.analysis?.job ? '다시 분석' : '제안 분석 요청' }}
              </button>
              <button v-if="current(row) && row.analysis?.job && row.analysis.job.status !== 'STALE'" class="button" type="button" :disabled="busy" @click="revoke(row)">이 분석 동의 철회</button>
            </template>
            <p v-else role="status">{{ row.error }}</p>
          </th></tr></thead>
          <tbody><tr v-for="item in posting.items" :key="item.itemId">
            <th scope="row">{{ item.title }}<small>공고 범위 {{ scopeLabels[item.state] }}</small><small>{{ item.text }}</small></th>
            <td v-for="row in columns" :key="row.applicant.applicationId">
              <template v-if="row.application && matchesPosting(row)">
                <p><strong>제안 원문</strong> {{ answer(row, item.itemId)?.text || '미기재' }}</p>
                <p v-if="answer(row, item.itemId)"><small>제출 범위 {{ labels[answer(row, item.itemId)!.state] }}</small></p>
                <template v-if="finding(row, item.itemId)">
                  <strong :data-result="finding(row, item.itemId)!.status">{{ labels[finding(row, item.itemId)!.status] }}</strong>
                  <p>{{ finding(row, item.itemId)!.explanation }}</p>
                  <p v-if="finding(row, item.itemId)!.question"><strong>확인 질문</strong> {{ finding(row, item.itemId)!.question }}</p>
                  <button v-if="canWrite && row.application && finding(row, item.itemId)!.question" type="button" class="button" :disabled="busy"
                    @click="emit('clarify', row.application.applicationId, row.application.applicationRevisionId, row.application.postingRevisionId, item.itemId, finding(row, item.itemId)!.question!)">이 질문으로 조건 협의</button>
                </template>
              </template>
              <p v-else-if="row.application">이전 공고에 제출한 지원서</p>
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
</style>

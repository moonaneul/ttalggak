<script setup lang="ts">
import { displayText } from "./display-label"
import { visibleQuestions } from './consult-questions'
import HelpTip from "./HelpTip.vue"
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import DataNotice from './DataNotice.vue'
import { Sparkles } from 'lucide-vue-next'
import { api, ApiError, post, write } from './change-api'
import type { Job, Policy } from './change-api'
import type { IntakeDraft, RequestItem } from './intake-api'
import { answerSource, storeReceipt, readReceipt, proposalDiff, type AppliedDraft, type Receipt, type Suggestion } from './intake-status'

type Result = {
  suggested_items: Suggestion[]
  excluded_item_keys?: string[]
  questions: { question_id: string; question: string; reason: string }[]
}
const props = withDefaults(defineProps<{ draft: IntakeDraft; receipt?: Receipt }>(), { receipt: () => [] })
const emit = defineEmits<{ updated: [draft: IntakeDraft, receipt: Receipt]; locate: [index: number]; working: [value: boolean]; review: []; reply: [text: string]; extra: [text: string] }>()
const stopKey = 'consult-end:' + props.draft.draftId
function stopped(version: number) {
  try { return sessionStorage.getItem(stopKey) === String(version) } catch { return false }
}
const finished = ref(stopped(props.draft.rowVersion))
const previousChoices = ref<string[]>([])
function review() {
  if (busy.value || hasAnswer.value || picks.value.length || extra.value.trim()) return
  if (job.value?.status === 'SUCCEEDED' && job.value.result?.suggested_items.length) {
    emit('review')
    return
  }
  finishReview()
}
function finishReview() {
  finished.value = true
  consent.value = false
  window.clearTimeout(timer)
  try { sessionStorage.setItem(stopKey, String(props.draft.rowVersion)) } catch { /* in-memory only */ }
  emit('review')
}
function resume() {
  finished.value = false
  moreConsult.value = true
  pollStarted = Date.now()
  try { sessionStorage.removeItem(stopKey) } catch { /* in-memory only */ }
  if (job.value && waiting.value) void run(() => refresh(job.value!.aiRunId))
}
const base = '/drafts/' + props.draft.draftId
const policy = ref<Policy>()
const consent = ref(false)
const revokeDialog = ref<HTMLDialogElement>()
const job = ref<Job<Result>>()
const answers = ref<Record<string,string>>({})
const picks = ref<string[]>([])
const changes = computed(() => new Map(job.value?.result?.suggested_items.map(item =>
  [item.item_id, proposalDiff(props.draft, item, audience.value[item.item_id] ?? 'COMMON')]) ?? []))
const audience = ref<Record<string,RequestItem['audience']>>({})
const busy = ref(false)
const message = ref('')
const moreConsult = ref(false)
const pollPaused = ref(false)
let pollStarted = Date.now()
const waiting = computed(() => !pollPaused.value && (job.value?.status === 'PENDING' || job.value?.status === 'RUNNING'))
// The receipt can arrive from the parent after the history request. A new run always takes precedence.
const closed = computed(() => finished.value || (props.receipt.length > 0 && !moreConsult.value &&
  (!job.value || job.value.status === 'STALE')))
const controller = new AbortController()
const sourceKeys = ref<string[]>([])
const extra = ref('')
const questions = computed(() => visibleQuestions(props.draft, job.value?.result?.questions ?? []).filter(q =>
  q.question_id !== 'q-clarify_action' || !job.value?.result?.suggested_items.length).map(q =>
  q.question_id === 'q-clarify_action' ? { ...q, question:'가장 먼저 만들고 싶은 기능 하나를 알려주시겠어요?' } : q))
const unclear = computed(() => job.value?.result?.questions.some(q => q.question_id === 'q-clarify_action'))
const canAddExtra = computed(() => !questions.value.length && !props.draft.items.some(i => i.title === '추가 요청'))
const canApply = computed(() => !!picks.value.length && !hasAnswer.value &&
  (!extra.value.trim() || props.draft.items.length + picks.value.length < 50))

const expandedRun = ref<string>()
// Keep specific constraints, migration questions and unresolved choices visible.
const optionalFields = computed(() => {
  const items = job.value?.result?.suggested_items
  const q = questions.value[0]
  return !!items?.length && items.every(i => i.state === 'KNOWN') &&
    questions.value.length === 1 && q?.question_id === 'q-detail' &&
    q.reason.startsWith('실제 개인정보는') &&
    /^(?:[가-힣A-Za-z0-9]{1,10} ){0,2}(예약|접수|신청)할 때 어떤 항목을 기록하면 될까요\?$/.test(q.question) &&
    !/권한|개인정보|민감|동의|수집|제외|수기|종이|비공개|보안|필수/.test(props.draft.brief)
})
const hasAnswer = computed(() => questions.value.some(q => answers.value[q.question_id]?.trim()))
watch(hasAnswer, () => { consent.value = false })
const savedAnswers = computed(() => props.draft.consultationAnswers.map((answer,i) => {
  const source = sourceKeys.value[i]
  const cited = job.value?.status === 'SUCCEEDED'
    ? job.value.result?.suggested_items.filter(item => item.source_ids?.includes(source)) ?? [] : []
  const applied = props.receipt.filter(row => row.refs.includes(source))
  return { ...answer, cited, applied }
}))
async function indexAnswers(draft: IntakeDraft) {
  sourceKeys.value = await Promise.all(draft.consultationAnswers.map(a =>
    a.aiRunId && crypto.subtle ? answerSource(a.aiRunId, a.questionId) : ''))
}
const panel = ref<HTMLFieldSetElement>()
function editBrief() {
  const field = document.querySelector<HTMLTextAreaElement>('#intake-editor textarea')
  field?.focus()
  field?.scrollIntoView({ block: 'center' })
}
function showResult() {
  void nextTick(() => panel.value?.scrollIntoView({ block: 'start' }))
}
const states = { KNOWN: '정해짐', EXCLUDED: '제외', UNDECIDED: '미정' }
const excludedTitles = computed(() => [...new Set((job.value?.result?.excluded_item_keys ?? []).map(key =>
  job.value?.result?.suggested_items.find(item => item.item_key === key)?.title
  ?? props.draft.items.find(item => item.itemKey === key)?.title ?? '제외 항목'))])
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
    if (code === 'RATE_LIMITED') message.value = '오늘 상담 횟수를 모두 사용했어요. 저장한 초안에서 작업을 직접 작성하거나 공고를 검토하세요.'
    else if (code === 'AI_SERVICE_NOT_CONFIGURED') message.value = '지금은 AI 상담을 이용할 수 없어요. 의뢰는 직접 작성할 수 있어요.'
    else if (code === 'STALE_REVISION') message.value = '의뢰가 변경됐어요. 저장된 초안을 다시 열어 주세요.'
    else message.value = '상담 요청을 처리하지 못했어요. 저장한 의뢰는 직접 편집할 수 있어요.'
  } finally {
    busy.value = false
    if (!controller.signal.aborted) emit('working', false)
  }
}
async function refresh(id: string) {
  const latest = await api<Job<Result>>('/ai-runs/' + id, { signal: controller.signal })
  if (controller.signal.aborted) return
  job.value = latest
  for (const item of latest.result?.suggested_items ?? []) audience.value[item.item_id] ??= props.draft.items.find(old => old.itemId === item.item_id)?.audience ?? 'COMMON'
  if (waiting.value && Date.now() - pollStarted >= 120000) {
    pollPaused.value = true
    message.value = '상담이 오래 걸려 자동 확인을 멈췄어요. 결과를 다시 확인하거나 의뢰를 직접 작성해 등록할 수 있어요.'
  }
  if (waiting.value && !finished.value && !controller.signal.aborted) {
    // Check more often near the usual completion time, back off on slow runs.
    const elapsed = Date.now() - pollStarted
    const delay = elapsed < 1600 ? 1000 : elapsed < 8500 ? 550 : 2000
    timer = window.setTimeout(() => run(() => refresh(id)), delay)
  }
}
let timer: number | undefined
onUnmounted(() => { controller.abort(); window.clearTimeout(timer); emit('working', false) })
onMounted(() => run(async () => {
  const [currentPolicy, history] = await Promise.all([
    api<Policy>('/ai-consultation-policy', { signal: controller.signal }),
    api<{items: Job<Result>[]}>(base + '/consultations', { signal: controller.signal }),
    indexAnswers(props.draft),
  ])
  if (controller.signal.aborted) return
  policy.value = currentPolicy
  if (history.items.length) await refresh(history.items[0].aiRunId)
}))
async function requestConsultation(version: number) {
  if (!policy.value || !consent.value || ['PENDING', 'RUNNING'].includes(job.value?.status ?? '') || controller.signal.aborted) return
  const body = { expectedVersion: version, allowAiUse: true, consentVersion: policy.value.version }
  const next = await post<Job<Result>>(base + '/consultations', body, key('start',body))
  attempt = undefined
  consent.value = false
  answers.value = {}
  picks.value = []
  audience.value = {}
  pollPaused.value = false
  pollStarted = Date.now()
  job.value = next
  showResult()
  await refresh(next.aiRunId)
}
function start() {
  if (hasAnswer.value || picks.value.length) return
  return run(() => requestConsultation(props.draft.rowVersion))
}
function save(action: 'answer' | 'apply') {
  const current = job.value
  if (!current?.result || current.status !== 'SUCCEEDED') return
  const result = current.result
  const version = { expectedDraftVersion: props.draft.rowVersion, aiRunId: current.aiRunId }
  return run(async () => {
    if (action === 'answer') {
      const submitted = questions.value.map(q => ({
        questionId: q.question_id, answerText: answers.value[q.question_id]?.trim(),
      })).filter(a => a.answerText)
      if (!submitted.length) return
      const body = { ...version, answers: submitted }
      const draft = await post<IntakeDraft>(base + '/consultation-answers', body, key(action,body))
      previousChoices.value = result.suggested_items.filter(i => picks.value.includes(i.item_id)).map(i => i.title)
      picks.value = []
      const requestAgain = consent.value
      answers.value = {}
      job.value = undefined
      emit('updated', draft, readReceipt(draft))
      await indexAnswers(draft)
      showResult()
      if (requestAgain) {
        consent.value = true
        try { await requestConsultation(draft.rowVersion) }
        catch (cause) {
          message.value = cause instanceof ApiError && cause.code === 'RATE_LIMITED'
            ? '답변은 저장했어요. 오늘 상담 횟수를 모두 사용해서 새 제안은 내일 받을 수 있어요. 지금은 맡길 작업을 직접 작성할 수 있어요.'
            : cause instanceof ApiError && cause.code === 'AI_SERVICE_NOT_CONFIGURED'
            ? '답변을 저장했어요. 지금은 AI 상담을 이용할 수 없어요.'
            : '답변은 저장했지만 새 제안을 불러오지 못했어요. 초안을 다시 열어 주세요.'
        }
      } else message.value = '답변을 저장했어요. 다시 상담하면 새 제안을 확인할 수 있어요.'
    } else {
      if (!picks.value.length || hasAnswer.value) return
      const selectedItems = picks.value.map(itemId => ({ itemId, audience: audience.value[itemId] ?? 'COMMON' }))
      const body = { ...version, selectedItems }
      const saved = await post<AppliedDraft>(base + '/consultation-results/apply', body, key(action,body))
      emit('updated', saved.draft, storeReceipt(saved, result.suggested_items))
      job.value = undefined
      picks.value = []
      consent.value = false
      moreConsult.value = false
      previousChoices.value = []
      const refs = selectedItems.flatMap(p => result.suggested_items.find(i => i.item_id === p.itemId)?.source_ids ?? [])
      const missing = savedAnswers.value.filter((a,i) => !refs.includes(sourceKeys.value[i]) && !a.applied.length && !['q-budget','q-delivery_date'].includes(a.questionId))
      message.value = missing.length ? '선택한 작업만 저장했어요. 작업과 연결되지 않은 답변이 있어요. 등록 전에 내용을 확인하세요.' : '선택한 작업을 반영했어요. 아래에서 공고를 등록하세요.'
      await nextTick()
      finishReview()
      if (extra.value.trim()) {
        emit('extra', extra.value.trim())
        extra.value = ''
      }
    }
  })
}
function revoke(id: string) {
  return run(async () => {
    window.clearTimeout(timer)
    await write('DELETE', '/ai-runs/' + id + '/consent', undefined, key('revoke',{ id }))
    job.value = undefined
    answers.value = {}
    picks.value = []
    consent.value = false
    previousChoices.value = []
    message.value = '이번 AI 상담에 대한 동의를 철회했어요.'
  })
}
</script>

<template>
  <fieldset ref="panel" class="fields consultation-card" :disabled="busy">
    <legend class="sr-only">AI 의뢰 상담</legend>
    <header class="ai-intro"><h2><Sparkles :size="20" aria-hidden="true" /> <HelpTip label="AI 상담"><template #anchor>AI 의뢰 상담</template>AI가 더 필요한 내용을 묻고 초안과 답변을 바탕으로 작업을 제안해요. 고른 작업만 초안에 추가돼요.</HelpTip></h2></header>
    <div class="finish-consult">
      <p v-if="closed">상담을 마쳤어요. 저장한 작업만 공고에 들어가요.</p>
      <p v-else-if="hasAnswer">작성한 답변을 저장하거나 지운 뒤 공고를 검토할 수 있어요.</p>
      <p v-else-if="picks.length">선택한 작업을 초안에 반영하거나 선택을 해제해 주세요.</p>
      <p v-else>추가 질문은 선택 사항이에요. 필요한 제안만 초안에 반영한 뒤 공고를 검토하세요.</p>
      <button type="button" class="button primary" :disabled="hasAnswer || !!picks.length || !!extra.trim()" @click="review">
        {{ !closed && job?.status === 'SUCCEEDED' ? '이대로 공고 검토하기' : '공고 검토하기' }}
      </button>
      <button v-if="closed" type="button" @click="resume">상담 다시 열기</button>
    </div>
    <p v-if="message" role="status">{{ message }}</p>
    <section v-if="receipt.length" class="receipt" role="status">
      <strong>초안에 {{ receipt.length }}개 반영 완료</strong>
      <button v-for="row in receipt" :key="row.index" type="button" class="text-link" @click="emit('locate',row.index)">
        항목 {{ row.index + 1 }} · {{ displayText(draft.items[row.index].title) }} 보기
      </button>

    </section>
    <section v-if="savedAnswers.length" class="saved">
      <h3>내 답변 {{ savedAnswers.length }}건</h3>
      <div v-for="a in savedAnswers" :key="a.questionId" class="answer">
        <small>AI 질문　{{ a.questionText }}</small>
        <strong>내 답변　“{{ a.answerText }}”</strong>
        <div v-if="a.applied.length">
          <button v-for="row in a.applied" :key="row.index" type="button" class="text-link" @click="emit('locate',row.index)">
            초안 반영 · {{ displayText(draft.items[row.index].title) }}
          </button>
        </div>
        <span v-else-if="waiting">답변을 포함해 분석 중</span>
        <span v-else-if="a.cited.length">아래 제안에 사용됨 · {{ displayText(a.cited.map(s => s.title).join(', ')) }}</span>
        <span v-else-if="['q-budget','q-delivery_date'].includes(a.questionId)">금액·날짜는 위 입력란에 저장된 값이 적용돼요. 설명에 적힌 이전 값도 확인해 주세요.
          <button type="button" class="text-link" @click="editBrief">의뢰 내용 확인하기</button>
        </span>
        <div v-else-if="job?.status === 'SUCCEEDED'">
          <p>아직 작업에 반영되지 않았어요. 공개할 내용만 남기고 저장해 주세요.</p>
          <button v-if="draft.items.length < 50 && a.answerText.length <= 2000" type="button"
            :disabled="!!picks.length || hasAnswer || !!extra.trim()" @click="emit('reply', a.answerText)">답변을 작업으로 편집</button>
        </div>
        <span v-else-if="receipt.length">선택한 작업과 연결된 답변 없음</span>
        <span v-else>답변 저장됨</span>
      </div>
    </section>
    <template v-if="!closed">
    <p v-if="waiting" role="status">{{ job?.status === 'PENDING' ? '상담 대기 중…' : '의뢰 내용 정리 중…' }} 초안은 저장됐어요. 1분 이상 걸릴 수 있어요. 기다리지 않고 공고를 검토해도 돼요.</p>
    <button v-if="pollPaused || (waiting && message)" class="button" @click="pollPaused = false; pollStarted = Date.now(); run(() => refresh(job!.aiRunId))">결과 다시 확인</button>
    <p v-if="job?.status === 'FAILED'">상담 결과를 받지 못했어요. 다시 요청하거나 직접 작성해 주세요.</p>
    <p v-if="job?.status === 'STALE' && !receipt.length && !savedAnswers.length">초안이 바뀌어 이전 제안은 더 이상 쓸 수 없어요.</p>
    <template v-if="job?.status === 'SUCCEEDED' && job.result">
      <p v-if="previousChoices.length" role="status">이전에 고른 작업 · {{ previousChoices.join(' · ') }}. 답변으로 초안이 바뀌었어요. 새 제안을 확인하고 다시 선택해 주세요.</p>
      <p v-if="unclear && job.result.suggested_items.length" role="status">요청 중 작업으로 정리하지 못한 부분이 있어요. 아래 제안을 확인하고 빠진 내용만 추가해 주세요.</p>
      <button v-if="optionalFields && expandedRun !== job.aiRunId && !hasAnswer" type="button" class="button"
        @click="expandedRun = job.aiRunId">기록할 항목도 정하기 (선택)</button>
      <form v-else-if="questions.length" class="fields questions" @submit.prevent="save('answer')">
        <h3>AI의 추가 질문 (선택) <span class="badge">{{ questions.length }}</span></h3>
        <div v-for="q in questions" :key="q.question_id" class="consult-question">
          <label :for="'consult-reply-' + q.question_id">{{ q.question }}</label>
          <small v-if="q.question_id === 'q-detail' && q.reason.startsWith('실제 개인정보는')">{{ q.reason }}</small>
          <div v-if="q.question_id === 'q-confirm-detail' && /항목.*(?:생략해도|입력하지 않아도)/.test(q.question)" class="reply-options">
            <button v-for="choice in ['생략 가능', '모두 필수', '미정']" :key="choice" type="button"
              :aria-pressed="answers[q.question_id] === choice"
              @click="answers[q.question_id] = answers[q.question_id] === choice ? '' : choice">{{ choice }}</button>
          </div>
          <textarea :id="'consult-reply-' + q.question_id" v-model="answers[q.question_id]" maxlength="2000" rows="2" placeholder="답변을 입력하세요"></textarea>
        </div>
        <template v-if="hasAnswer">
          <small>답변을 저장하면 이전 제안은 만료돼요. 새 제안에서 필요한 작업을 다시 선택해 주세요.</small>
          <div v-if="policy" class="consent-row">
            <label><input v-model="consent" type="checkbox"> 새 답변을 포함한 재상담에 동의합니다.</label>
            <DataNotice title="데이터 이용 안내">{{ policy.content }}</DataNotice>
          </div>
          <button type="submit" class="primary">{{ consent ? '답변 저장 후 다시 상담' : '답변만 저장' }}</button>
        </template>
        <small v-else-if="picks.length">작업을 고른 상태에서도 답변할 수 있어요.</small>
      </form>
      <form v-if="job.result.suggested_items.length" class="fields" @submit.prevent="save('apply')">
        <h3>AI가 제안한 작업 {{ job.result.suggested_items.length }}개</h3>
        <p>맡길 작업의 체크박스를 선택하고 아래 반영 버튼을 누르세요. 추가 상담 없이 등록할 수 있어요.</p>
        <p v-if="hasAnswer" class="muted">선택한 작업은 아래에서 검토할 수 있어요. 입력한 답변을 먼저 저장하고 새 제안을 확인해 주세요.</p>
        <div v-for="item in job.result.suggested_items" :key="item.item_id" class="proposal">
          <label><input v-model="picks" type="checkbox" :value="item.item_id">
            {{ displayText(item.title) }} <span>{{ item.kind === 'FEATURE' ? '기능' : '조건' }} · {{ states[item.state] }}</span>
          </label>
          <div v-for="source in savedAnswers.filter(a => a.cited.some(s => s.item_id === item.item_id))" :key="source.questionId" class="answer-source"><b>이 제안에 사용한 내 답변</b>“{{ source.answerText }}”</div>
          <p v-if="!changes.get(item.item_id)"><span class="badge">신규</span> {{ item.text }}</p>
          <div v-else-if="changes.get(item.item_id)?.length" class="proposal-changes">
            <div v-for="[field,before,after] in changes.get(item.item_id)" :key="field">
              <strong>{{ field }}</strong>
              <div><small>기존</small> {{ before || '없음' }}</div>
              <div class="after"><small>AI 제안</small> {{ after || '없음' }}</div>
            </div>
          </div>
          <p v-else class="muted">기존과 같음 · {{ item.text }}</p>
          <label v-if="picks.includes(item.item_id)">이용 대상<select v-model="audience[item.item_id]">
            <option value="COMMON">공통</option><option value="CUSTOMER">고객</option><option value="OWNER">운영자</option>
          </select></label>
          <small v-if="picks.includes(item.item_id) && /권한|만 |만이 |본인|자신의/.test(item.text)">이용 대상은 공고 분류예요. 누가 어떤 일을 할 수 있는지는 작업 설명에서 확인해 주세요.</small>
        </div>
        <button class="button primary" :disabled="!canApply">{{ picks.length ? '선택한 ' + picks.length + '개 초안에 반영' : '선택한 항목 반영' }}</button>
      </form>
      <p v-else-if="!questions.length && savedAnswers.length">답변에서 새 작업을 구분하지 못했어요. 위에서 답변을 편집하거나 의뢰 내용을 더 구체적으로 적어 주세요.</p>
      <p v-else>새 제안이 없어요. {{ draft.items.length ? '현재 작업을 검토하거나 추가 질문에 답해 주세요.' : '질문에 답하거나 공고 검토에서 맡길 작업 한 가지를 직접 적어 주세요.' }}</p>
      <small v-if="excludedTitles.length">제외 · {{ excludedTitles.join(', ') }}</small>
      <div v-if="canAddExtra && job.result.suggested_items.length" class="fields">
        <label>그 외에 추가로 넣고 싶은 기능이 있나요? (선택)
          <textarea v-model="extra" rows="2" maxlength="1000" placeholder="없으면 바로 공고를 검토하세요."></textarea>
        </label>
        <small>함께 넣을 AI 제안을 위에서 선택하세요. 추가 요청은 직접 수정할 수 있는 작업으로 열려요.</small>
        <button v-if="extra.trim()" type="button" :disabled="draft.items.length + picks.length >= 50" @click="picks.length ? save('apply') : emit('extra',extra)">추가 요청 반영하기</button>
        <small v-if="extra.trim() && draft.items.length + picks.length >= 50">작업을 최대 50개까지 넣을 수 있어요. 추가 요청을 넣으려면 작업 수를 줄여 주세요.</small>
      </div>
    </template>
    <div v-if="policy && (!receipt.length || moreConsult || job?.status === 'SUCCEEDED') && !['PENDING', 'RUNNING'].includes(job?.status ?? '') && !hasAnswer && !picks.length" class="consult-run">

      <div class="consent-row">
        <label><input v-model="consent" type="checkbox"> 이번 상담에 초안과 저장된 답변을 사용하는 데 동의합니다.</label>
        <DataNotice title="데이터 이용 안내">{{ policy.content }}</DataNotice>
      </div>
      <button type="button" :class="{ primary: !job }" :disabled="!consent" @click="start">{{ job || receipt.length || savedAnswers.length ? '다시 상담하기' : 'AI 상담 시작' }}</button>
    </div>
    <button v-if="receipt.length && !waiting && !moreConsult && job?.status !== 'SUCCEEDED'" type="button" @click="resume">추가 상담 열기</button>
    </template>
    <template v-if="job && job.status !== 'STALE'">
      <button type="button" class="policy-link revoke" @click="revokeDialog?.showModal()">기존 상담 동의 철회</button>
      <dialog ref="revokeDialog" class="modal" aria-label="기존 상담 동의 철회">
        <h3>이번 AI 상담에 대한 동의를 철회할까요?</h3>
        <p>철회하면 상담 결과는 쓸 수 없지만 초안에 추가한 작업은 남아요.</p>
        <div class="center-buttons">
          <button type="button" @click="revokeDialog?.close()">취소</button>
          <button type="button" class="danger" @click="revokeDialog?.close(); revoke(job.aiRunId)">동의 철회</button>
        </div>
      </dialog>
    </template>
  </fieldset>
</template>

<style scoped>
.finish-consult { display:flex; align-items:center; flex-wrap:wrap; gap:10px; }
.finish-consult p { flex:1 1 260px; margin:0; word-break:keep-all; }
.consultation-card { min-width: 0; margin: 22px 0; padding: 16px; border: 1px solid var(--border); border-radius: 12px; scroll-margin: 90px; }
.consultation-card legend { display:flex; align-items:center; gap:8px; flex-wrap:wrap; font-weight:750; }
.consultation-card legend { padding: 0 6px; color:var(--accent); }
.consultation-card :is(h3,p) { margin:0; }
.consultation-card :is(small,.answer span,.proposal span) { color:var(--muted); font-size:13px; line-height:1.5; font-weight:500; }
.proposal-changes > div { display:grid; gap:5px; padding-block:6px; overflow-wrap:anywhere; white-space:pre-wrap; }
.proposal-changes small { display:inline-block; min-width:36px; font-weight:700; }
.proposal-changes .after { color:var(--green-text); }
.answer,.proposal,.receipt,.saved { display:grid; gap:6px; min-width:0; }
.answer,.proposal { border-top:1px solid var(--border); padding-top:10px; }
.answer strong { white-space:pre-wrap; }
.questions,.saved,.receipt { background:var(--soft); padding:14px; border-radius:10px; }
.receipt { background:var(--green-soft); color:var(--green-text); }
.consultation-card .text-link { text-align:left; justify-self:start; min-height:30px; padding:0; }
.proposal select { max-width:220px; }
.proposal label:first-child { flex-wrap:wrap; }
.proposal label:first-child span { margin-left:auto; }
.consult-run { display:grid; gap:10px; border-top:1px solid var(--border); padding-top:14px; }
.consult-run:first-of-type { border:none; padding:0; }
.consent-row { display:flex; align-items:center; gap:4px 12px; flex-wrap:wrap; }
.proposal { padding:14px; border:1px solid var(--border); border-radius:10px; }
.proposal:has(input:checked) { border-color:var(--ink); background:var(--soft); }
.proposal p,.proposal small { margin-left:25px; }
.revoke { justify-self:end; }
.consultation-card .modal p { margin-top:12px; }
.consultation-card.fields { gap:22px; padding:clamp(16px,3vw,28px); line-height:1.7; }
.consultation-card .answer { padding:14px 0; gap:8px; }
.consultation-card .proposal { gap:10px; padding:18px; }
.consultation-card .questions { gap:18px; }
.consult-question { display:grid; gap:10px; min-width:0; }
.reply-options { display:flex; flex-wrap:wrap; gap:8px; }
.reply-options button[aria-pressed="true"] { background:#176951; border-color:#176951; color:white; }
.consultation-card .answer .text-link { color:var(--green-text); }
.ai-intro h2 { display:flex; align-items:center; gap:8px; color:#a34110; }
.ai-intro p { margin-top:8px; color:var(--muted); line-height:1.6; font-size:14px; }
.consultation-card .saved { gap:14px; padding:20px; }
.consultation-card .answer { padding:16px; border:0; border-radius:10px; background:white; gap:9px; }
.consultation-card .answer small { font-size:14px; font-weight:600; }
.consultation-card .answer strong { line-height:1.6; font-size:17px; }
.consultation-card .answer span { width:fit-content; padding:5px 9px; color:#265585; background:#eef5fc; border-radius:6px; }
.team-app .consultation-card .consent-row { background:#f2f5fa; border-radius:10px; padding:15px 17px; font-size:14px; justify-content:space-between; }
.team-app .consultation-card .consent-row label { font-weight:500; line-height:1.6; flex:1 1 260px; }
.team-app .consultation-card :is(.consult-run,.fields) > button { justify-self:end; }
.team-app .consultation-card .answer-source { color:#146149; border-left:3px solid #a8dccc; padding-left:12px; overflow-wrap:anywhere; }
.team-app .consultation-card .saved { background:#f3f6fa; }
.team-app .consultation-card .saved .answer { background:transparent; padding:0; }
.team-app .consultation-card .answer + .answer { border-top:1px solid var(--border); padding-top:14px; }
.consultation-card .saved .answer { gap:9px; padding-block:16px; line-height:1.6; }
.consultation-card .proposal .answer-source { display:grid; gap:5px; background:#f0f5ff; padding:12px 16px; border-radius:8px; color:#243955; font-size:15px; margin-block:12px; }
.answer-source b { font-size:13px; color:#355783; }
.proposal-changes > div { margin-top:8px; line-height:1.6; }
.proposal-changes small { min-width:60px; }
.proposal-changes .after { color:var(--ink); font-weight:650; }
.proposal-changes > div { grid-template-columns:repeat(auto-fit,minmax(min(100%,14rem),1fr)); gap:10px; }
.proposal-changes > div > strong { grid-column:1/-1; }
.proposal-changes > div > div { background:#f4f5f7; border-radius:10px; padding:12px 14px; color:#4a5563; }
.proposal-changes > div > .after { background:#eaf7f0; color:#164e3b; }
.proposal-changes > div small { display:block; margin-bottom:6px; color:inherit; }
.team-app .consultation-card .consult-run { margin-top:14px; padding:18px; background:var(--soft); border:0; border-radius:12px; gap:16px; }
.team-app .consultation-card .revoke { justify-self:start; color:var(--muted); margin-top:8px; font-size:14px; }
</style>

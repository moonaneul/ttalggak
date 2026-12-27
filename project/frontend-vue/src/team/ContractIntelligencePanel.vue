<script setup lang="ts">
import HelpTip from './HelpTip.vue'
import { Sparkles } from 'lucide-vue-next'
import { paymentWindow, paymentPrompt } from "./payment-guidance"
import { displayText } from "./display-label"
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { ApiError, post } from './change-api'
import { readPaymentReview, readContractPreview, validGuard, topicLabels, unresolvedLabel } from './contract-intelligence-view'
import type { PaymentReview, ContractPreviewView, Guard } from './contract-intelligence-view'
import { conditionGuide, type ConditionGuide, type Topic } from './contract-intelligence-view'
import { clauseLabels, clauseTasks, readClauseReview, type ClauseTask, type ClauseResult } from './contract-intelligence-view'
import ContractReviewFindings from './ContractReviewFindings.vue'
import { editBase, readEdit, type EditBase, type Finding, type ReviewChange, type ReviewTopic } from './contract-review-edits'
import { gapFindings } from './contract-gaps'
import type { InitialDraft } from './intake-api'

const demoLawDate = import.meta.env.VITE_DEMO_LAW_DATE
const props = defineProps<{
  workspace: string; memberId: string; draft: Pick<InitialDraft, 'revisionId' | 'rowVersion' | 'stateEpoch' | 'snapshotHash'>
  disabled?: boolean; editable?: boolean; brief?: string
}>()
const emit = defineEmits<{ apply: [change:ReviewChange] }>()
const base = ref<EditBase>()
const findings = ref<Finding[]>([])
const batch = ref(false)
const stopRequested = ref(false)
const started = ref(false)
const failed = ref<ReviewTopic[]>([])
const label = (key:ReviewTopic) => key === 'PAYMENT' ? '지급 조건' : clauseLabels[key]
function recordFinding(topic:ReviewTopic, raw:unknown, question?:string|null) {
  failed.value = failed.value.filter(t=>t!==topic)
  if (!question) return
  const isPayment=topic==='PAYMENT'
  const clause=isPayment ? undefined : clauseResults.value[topic]
  const payment=isPayment ? paymentResult.value : undefined
  const cite=payment?.excerpts[0] ?? clause
  findings.value.push({topic,label:label(topic),question: isPayment && paymentNext.value ? paymentNext.value : question,edit:readEdit(raw, topic),
    priority:(payment ?? clause)?.status==='REVIEW_REQUIRED',
    original:isPayment ? result.value?.payment?.clause : result.value?.clauseSources[topic],
    reason:payment?.application ?? clause?.reason ?? undefined,
    cite:cite?.law && cite.text ? {law:cite.law,text:cite.text,label:cite.label} : undefined,
    cross:payment?.crossReference
  })
}
function clearBatch() {
  base.value=undefined
  findings.value=[]
  batch.value=false
  started.value=false
  stopRequested.value=false
  failed.value=[]
}
const result = ref<ContractPreviewView | null>(null)
const relativePayment = computed(() => paymentWindow(result.value?.payment?.clause ?? ''))
const paymentNext = computed(() => result.value?.payment?.dueDate ? '' :
  paymentPrompt(relativePayment.value, paymentResult.value?.question ?? null))
const guides = ref<Partial<Record<Topic,ConditionGuide|null>>>({})
const paymentEnabled = (import.meta.env.VITE_CONTRACT_PAYMENT_REVIEW ?? (import.meta.env.PROD ? 'true' : 'false')) === 'true'
const clausesEnabled = (import.meta.env.VITE_CONTRACT_CLAUSES_ENABLED ?? (import.meta.env.PROD ? 'true' : 'false')) === 'true'
const activeClause = ref<ClauseTask|null>(null)
const clauseResults = ref<Partial<Record<ClauseTask,ClauseResult>>>({})
const clauseError = ref('')
const paymentResult = ref<PaymentReview | null>(null)
const paymentBusy = ref(false)
const paymentError = ref('')
const busy = ref(false)
const error = ref('')
let sequence = 0
const guard = computed<Guard>(() => ({ workspaceId: props.workspace, revisionId: props.draft.revisionId,
  rowVersion: props.draft.rowVersion, stateEpoch: props.draft.stateEpoch, snapshotHash: props.draft.snapshotHash }))
const valid = computed(() => !!props.memberId && validGuard(guard.value) && !props.disabled)
const requestContext = computed(() => JSON.stringify([props.memberId, guard.value, props.disabled === true, props.editable === true, props.brief]))
const scopeLabel = { INCLUDED: '포함', EXCLUDED: '제외', DEFERRED: '미정' }
const differenceCount = computed(()=>result.value?.items.filter(i=>i.changed).length ?? 0)
function originalScope(scope:string|null) {
  if (!scope) return ''
  const key=scope.toUpperCase()
  return Object.hasOwn(scopeLabel,key) ? scopeLabel[key as keyof typeof scopeLabel] : '상태 확인 필요'
}
function clearPayment() { paymentBusy.value = false; paymentError.value = ''; paymentResult.value = null }
function clearClauses() { activeClause.value=null; clauseResults.value={}; clauseError.value='' }
function reset() { sequence++; clearBatch(); clearPayment(); clearClauses(); result.value = null; guides.value = {}; error.value = ''; busy.value = false }
watch(requestContext, reset, { flush: 'sync' })
onBeforeUnmount(reset)

async function prepare() {
  if (!valid.value || busy.value || paymentBusy.value || activeClause.value) return
  clearBatch()
  clearClauses()
  const captured = { ...guard.value }; const context = requestContext.value; const pending = ++sequence
  clearPayment(); result.value = null; guides.value = {}; error.value = ''; busy.value = true
  try {
    const raw = await post<unknown>(`/workspaces/${captured.workspaceId}/revisions/${captured.revisionId}/contract-intelligence/preview`, {
      expectedDraftVersion: captured.rowVersion, expectedEpoch: captured.stateEpoch, expectedSnapshotHash: captured.snapshotHash,
    })
    if (pending !== sequence || requestContext.value !== context || !valid.value) return
    const preview = readContractPreview(raw, captured)
    const checked = await Promise.all(preview.topics.map(async group =>
      [group.topic,await conditionGuide(group,preview.asOfKst,preview.snapshot)] as const))
    if (pending !== sequence || requestContext.value !== context || !valid.value) return
    guides.value = Object.fromEntries(checked.filter(([,guide])=>guide!==undefined))
    if (props.editable) base.value = editBase(raw,preview)
    if (clausesEnabled && base.value) findings.value = gapFindings(preview.items,base.value.original,props.brief ?? '')
    result.value = preview
  } catch (e) {
    if (pending !== sequence || requestContext.value !== context) return
    if (e instanceof ApiError && e.status === 409) error.value = '계약 정보가 변경되었어요. 최신 계약 상태를 확인한 후 다시 요청해 주세요.'
    else if (e instanceof ApiError && e.status === 401) error.value = '로그인이 만료되었어요. 다시 로그인해 주세요.'
    else if (e instanceof ApiError && e.status === 404) error.value = '계약서 AI에 연결할 수 없어요. 계약 접근 권한과 서버 연결을 확인해 주세요.'
    else if (e instanceof ApiError && [503, 504].includes(e.status)) error.value = '검토 준비 서비스를 사용할 수 없어요. 계약 내용은 변경되지 않았어요.'
    else error.value = '검토 자료를 확인하지 못했어요. 계약 내용은 변경되지 않았어요.'
  } finally { if (pending === sequence) busy.value = false }
}
async function reviewPayment() {
  const preview = result.value
  if (!paymentEnabled || !preview?.payment || !valid.value || paymentBusy.value || busy.value || activeClause.value) return
  const requestId = sequence
  const g = preview.guard
  const path = `/workspaces/${g.workspaceId}/revisions/${g.revisionId}/contract-intelligence/payment/`
  clearPayment()
  paymentBusy.value = true
  try {
    for (let i = 0; i < 77; i++) {
      if (i) await new Promise(resolve => setTimeout(resolve, i <= 4 ? 1500 : 3000))
      if (requestId !== sequence || !valid.value) return
      const raw = await post<unknown>(path + (i ? 'poll' : 'start'), {
        expectedDraftVersion:g.rowVersion, expectedEpoch:g.stateEpoch, expectedSnapshotHash:g.snapshotHash,
      })
      if (requestId !== sequence || !valid.value) return
      const checked = readPaymentReview(raw, preview)
      if (checked.status !== 'RUNNING') { paymentResult.value = checked; recordFinding('PAYMENT',raw,checked.question); return }
    }
    throw new Error('Timeout')
  } catch (e) {
    if (requestId !== sequence) return
    if (!failed.value.includes('PAYMENT')) failed.value.push('PAYMENT')
    if (e instanceof ApiError && [401,403,404,409].includes(e.status)) {
      reset()
      error.value = '접근 권한과 계약 버전을 다시 확인해 주세요.'
    } else if (e instanceof ApiError && e.status === 503) {
      paymentError.value = '지금은 AI 검토를 시작하거나 이어갈 수 없어요. 계약 내용은 그대로예요. 잠시 후 다시 시도하거나 원문을 직접 확인해 주세요.'
    } else paymentError.value = e instanceof Error && e.message==='Timeout'
      ? '지급 조건 검토 시간이 초과됐어요. 잠시 후 이어서 검토해 주세요.'
      : '지급 조건 검토를 완료하지 못했어요. 계약 내용은 변경되지 않았어요.'
  } finally { if (requestId === sequence) paymentBusy.value = false }
}
async function reviewClause(task:ClauseTask) {
  const preview=result.value
  if(!clausesEnabled || !preview?.clauseSources[task]?.trim() || !valid.value || activeClause.value ||
      paymentBusy.value || busy.value || clauseResults.value[task]) return
  const id=sequence, g=preview.guard
  const path=`/workspaces/${g.workspaceId}/revisions/${g.revisionId}/contract-intelligence/clauses/${task}/`
  activeClause.value=task
  clauseError.value=''
  try {
    for (let i=0;i<77;i++) {
      if(i) await new Promise(resolve=>setTimeout(resolve, i <= 4 ? 1500 : 3000))
      if(id!==sequence || !valid.value) return
      const raw=await post<unknown>(path+(i?'poll':'start'),{
        expectedDraftVersion:g.rowVersion,expectedEpoch:g.stateEpoch,expectedSnapshotHash:g.snapshotHash,
      })
      if(id!==sequence || !valid.value) return
      const checked=readClauseReview(raw,preview,task)
      if(checked.status!=='RUNNING') { clauseResults.value[task]=checked; recordFinding(task,raw,checked.question); return }
    }
    throw new Error('Timeout')
  } catch(e) {
    if(id!==sequence) return
    if(!failed.value.includes(task)) failed.value.push(task)
    if(e instanceof ApiError && [401,403,404,409].includes(e.status)){
      reset()
      error.value='접근 권한과 계약 버전을 다시 확인해 주세요.'
    } else clauseError.value=clauseLabels[task]+(e instanceof Error && e.message==='Timeout'
      ? ' 검토 시간이 초과됐어요. 잠시 후 이어서 검토해 주세요.'
      : ' 검토 결과를 받지 못했어요. 저장된 계약은 그대로예요.')
  } finally { if(id===sequence) activeClause.value=null }
}
const topicCount = clauseTasks.length + 1
const targets = computed<ReviewTopic[]>(() => {
  const view=result.value
  if (!view) return []
  const topics:ReviewTopic[] = paymentEnabled && view.payment ? ['PAYMENT'] : []
  if (clausesEnabled) topics.push(...clauseTasks.filter(t=>(view.payment || t==='WORK_SCOPE') && view.clauseSources[t].trim()))
  return topics
})
const outcome = (t:ReviewTopic) => (t==='PAYMENT' ? paymentResult.value : clauseResults.value[t])?.status
const held = computed(()=>targets.value.filter(t=>['HELD','NO_MATCH'].includes(outcome(t) ?? '')))
const remaining = computed(()=>targets.value.filter(t=>!outcome(t)))
const complete = computed(()=>targets.value.length-remaining.value.length)
const active = computed(()=>paymentBusy.value ? '지급 조건' : activeClause.value ? label(activeClause.value) : '')
async function reviewAll() {
  if (!valid.value || batch.value || busy.value || active.value) return
  if (!result.value) await prepare()
  if (!result.value || !valid.value || batch.value) return
  const id=sequence
  batch.value=started.value=true
  stopRequested.value=false
  try {
    for (const task of [...remaining.value]) {
      if (id!==sequence || !valid.value || stopRequested.value) break
      if (task==='PAYMENT') await reviewPayment()
      else await reviewClause(task)
      if (id!==sequence || !outcome(task)) break
    }
  } finally {
    if (id===sequence) batch.value=false
  }
}
const won = (n: number) => `${n.toLocaleString('ko-KR')}원`
function environmentText(raw: string) {
  try {
    const value = JSON.parse(raw)
    if (value && typeof value.note === 'string' && value.note.trim() && Object.keys(value).length === 1)
      return value.note
  } catch { /* Keep the original text when the environment is not a note object. */ }
  return raw
}
</script>

<template>
  <section class="account-panel contract-ai" aria-labelledby="contract-ai-title">
    <div class="review-head">
    <div class="ai-heading">
      <div>
        <div class="review-title">
          <Sparkles :size="21" aria-hidden="true" />
          <h2 id="contract-ai-title">계약서 AI</h2>
          <HelpTip label="계약서 AI">저장한 초안 전체를 검토하거나 필요한 조항만 골라 볼 수 있어요. 수정안을 골라도 직접 저장하기 전까지 원본은 그대로예요.</HelpTip>
        </div>
        <p v-if="demoLawDate" class="notice">시연용 법령 기준일 {{ demoLawDate }} · 이후 개정 사항은 반영되지 않았어요.</p>
      </div>
    </div>
    <div class="batch-toolbar">
      <button v-if="!started" class="button secondary" type="button" :disabled="!valid || busy || batch || paymentBusy || !!activeClause" @click="prepare">
        {{ busy ? '자료 확인 중…' : result ? '다시 확인' : '검토 자료 확인' }}
      </button>
      <template v-if="paymentEnabled && clausesEnabled">
      <button v-if="!batch && (!started || remaining.length)" type="button" class="button primary"
        :disabled="!valid || busy || !!active" @click="reviewAll">
        {{ started ? '남은 항목 이어서 검토' : '계약서 전체 검토' }}
      </button>
      <button v-if="batch" type="button" class="button secondary" :disabled="stopRequested" @click="stopRequested=true">
        {{ stopRequested ? '현재 항목 완료 후 멈춤' : '잠시 멈추기' }}
      </button>
      </template>
    </div>
    </div>
      <div v-if="started" role="status" class="progress" aria-live="polite">
        <strong>{{ batch ? active+' 검토 중' : remaining.length ? '검토 중단' : targets.length ? '검토 완료' : '검토할 문구가 없어요' }}</strong>
        <span> {{ complete }} / {{ targets.length }}</span>
        <progress v-if="targets.length" aria-label="계약서 검토 진행률" :max="targets.length" :value="complete"/>
      </div>
    <template v-if="started && result">
      <p v-if="!result.payment" class="notice">검수와 지급 조건을 저장하기 전에는 개발 범위만 검토해요.</p>
      <p v-else-if="targets.length < topicCount" class="subtle">원문이 없는 조항 {{ topicCount-targets.length }}개는 AI 검토에서 제외했어요. 작업에 따라 추가할 만한 조건은 따로 표시해요.</p>
      <p v-for="t in held" :key="t" class="subtle">
        <strong>{{ label(t) }} · 직접 확인</strong>
        {{ outcome(t)==='NO_MATCH' ? '검토할 원문을 찾지 못했어요. 저장한 조건에 이 내용이 있는지 확인해 주세요.'
          : t==='DEFECT' ? '작성된 조건만으로는 추가 보완이 필요한지 판단하기 어려워요. 무상 수정 대상과 기간, 오류를 접수할 방법이 명확한지 확인해 주세요.'
          : '검토 결과를 확정하기 어려워요. 저장된 원문과 양측이 합의한 내용을 대조해 주세요.' }}
      </p>
      <p v-if="failed.length" role="alert" class="error-message">{{ failed.map(label).join(' · ') }} 검토가 멈췄어요. 이어서 검토할 수 있어요.</p>
      <div v-if="remaining.length && !batch" class="subtle">
        남은 항목 {{ remaining.length }}개
        <HelpTip label="남은 항목">{{ remaining.map(label).join(' · ') }}</HelpTip>
      </div>
    </template>
    <ContractReviewFindings v-if="result && findings.length" :findings="findings" :base="editable ? base : undefined"
      :guard="result.guard" :locked="!valid || batch || !!active || busy" @apply="emit('apply',$event)" />
    <p v-if="editable && result?.payment && !base" class="notice">기존 검수 조건을 보존하기 위해 검토 결과만 표시해요.</p>
    <p v-if="disabled" class="notice">수정 중인 계약 조건을 먼저 저장해 주세요.</p>
    <p v-else-if="busy" role="status" class="notice">현재 합의 내용과 법령 자료를 불러오고 있어요.</p>
    <p v-if="error" role="alert" class="error-message">{{ error }}</p>
    <template v-if="result">
      <p v-if="started && (differenceCount || result.unresolved.length)" class="subtle">의뢰 내용과 다른 항목 {{ differenceCount }}개 · 미확정 조건 {{ result.unresolved.length }}개</p>
      <details class="detail review-sources" :open="!started">
      <summary>계약 원문과 법령 자료 · {{ result.asOfKst }} 기준</summary>
      <div role="status" class="notice">
        <strong>저장된 계약 초안 기준 · 법령 기준일 {{ result.asOfKst }}</strong>
        <p v-if="differenceCount || result.unresolved.length">
          최초 요청과 다른 항목 {{ differenceCount }}개 · 미확정 조건 {{ result.unresolved.length }}개
        </p>
        <ul v-if="differenceCount">
          <li v-for="row in result.items.filter(i => i.changed)" :key="row.requirementId">
            {{ row.source.title }} → {{ row.title }} · {{ scopeLabel[row.scopeType] }}
            <span v-if="row.source.answer"> · 지원 답변과 대조해 주세요.</span>
          </li>
        </ul>
        <p v-if="editable">초안을 저장하고 제출해야 상대방에게 전달돼요.</p>
      </div>

      <div class="facts-grid">
        <div><span>저장된 계약 금액</span><strong>{{ won(result.amountWon) }}</strong></div>
        <div><span>개발 기간</span><strong>{{ result.durationDays }}일</strong></div>
        <div><span>계약 조건</span><strong>{{ result.agreementState === 'SAVED_DRAFT_TERMS' ? '초안 조건 저장됨' : '미확정 조건 있음' }}</strong></div>
      </div>
      <details v-if="result.items.some(i=>i.additionalAmountWon || i.additionalDays)" class="detail breakdown">
        <summary>금액과 기간 산정 내역</summary>
        <div class="calculation"><span>기본 조건</span><span>{{ won(result.baseAmountWon) }}</span><span>{{ result.baseDurationDays }}일</span></div>
        <div v-for="item in result.items.filter(i=>i.additionalAmountWon || i.additionalDays)" :key="item.requirementId" class="calculation">
          <span>{{ displayText(item.title) }} · {{ scopeLabel[item.scopeType] }}</span>
          <span>{{ item.additionalAmountWon ? '+' + won(item.additionalAmountWon) : '변동 없음' }}</span>
          <span>{{ item.additionalDays ? '+' + item.additionalDays + '일' : '변동 없음' }}</span>
        </div>
        <div class="calculation"><strong>저장된 합계</strong><strong>{{ won(result.amountWon) }}</strong><strong>{{ result.durationDays }}일</strong></div>
      </details>
      <details class="detail source-compare">
        <summary>최초 요청과 계약 초안 비교 <span class="count">전체 {{ result.items.length }}개 · 차이 {{ differenceCount }}개</span></summary>
        <p class="article-text">제목, 문구, 포함 여부를 비교해요. 협의 과정에서 합의한 변경도 차이로 표시돼요.</p>
        <div v-for="item in result.items" :key="item.requirementId" class="requirement">
          <div class="source-pair">
            <div>
              <small>{{ item.source.direct ? '초대 원문' : '공고 원문' }}{{ item.source.scope ? ' · '+originalScope(item.source.scope) : '' }}</small>
              <strong>{{ displayText(item.source.title) }}</strong>
              <p>{{ item.source.text || '세부 내용 미기재' }}</p>
            </div>
            <div :class="{ 'source-different':item.changed }">
              <small>계약 초안 · {{ scopeLabel[item.scopeType] }}{{ item.changed ? ' · 차이 있음' : '' }}</small>
              <strong>{{ displayText(item.title) }}</strong>
              <p>{{ item.text }}</p>
            </div>
          </div>
          <p v-if="item.source.answer" class="answer"><strong>지원 당시 답변</strong> {{ item.source.answer }}</p>
        </div>
      </details>
      <details v-if="result.inspection" class="detail inspection">
        <summary>검수 일정과 기준 <span class="count">기준 {{ result.inspection.criteria.length }}개</span></summary>
        <dl class="inspection-period">
          <div><dt>검수 시작</dt><dd>{{ result.inspection.start }}</dd></div>
          <div><dt>검수 기간</dt><dd>{{ result.inspection.reviewDays }}일</dd></div>
          <div><dt>재검수 기간</dt><dd>{{ result.inspection.recheckDays }}일</dd></div>
        </dl>
        <div v-for="criterion in result.inspection.criteria" :key="criterion.criterionId" class="requirement">
          <strong>{{ displayText(criterion.title) }}</strong>
          <span class="count">{{ criterion.required ? '필수' : '선택' }} · {{ criterion.inspector }}</span>
          <dl class="inspection-fields">
            <dt>검수 방법</dt><dd>{{ criterion.method }}</dd>
            <dt>예상 결과</dt><dd>{{ displayText(criterion.expectedResult) }}</dd>
            <dt>검수 환경</dt><dd>{{ environmentText(criterion.environmentJson) }}</dd>
          </dl>
        </div>
      </details>
      <section v-if="result.payment" class="payment-check">
        <h3>지급 조건</h3>
        <p class="clause">{{ result.payment.clause }}</p>
        <p v-if="result.payment.dueDate">등록된 지급일 {{ result.payment.dueDate }}</p>
        <p v-else-if="relativePayment" class="date-check">계약서에 적힌 지급 기한은 ‘{{ relativePayment }}’예요. 기준이 되는 날짜가 정해지면 실제 지급일을 함께 확인해 주세요.</p>
        <p v-else class="date-check">고정 지급일이 없어요. 지급 시점을 정하는 조건이 있는지 확인하세요.</p>
        <button v-if="paymentEnabled && !paymentResult" class="button secondary" type="button" :disabled="batch || paymentBusy || !valid || !!activeClause" @click="reviewPayment">
          {{ paymentBusy ? '검토 중…' : 'AI로 지급 조건 검토' }}
        </button>
        <p v-if="paymentBusy" role="status">저장한 조건과 관련 법령을 검토 중이에요. 1분 이상 걸릴 수 있어요.</p>
        <p v-if="paymentError" role="alert" class="error-message">{{ paymentError }}</p>
        <p v-if="paymentResult?.status === 'HELD'" role="status">AI 검토 결과를 보류했어요. {{ relativePayment ? '기한을 셀 때 기준일과 휴일을 포함할지 양측이 확인해 주세요.' : '언제부터 며칠 안에 지급할지 원문에서 확인해 주세요.' }} 검토 결과는 계약을 바꾸지 않아요.</p>
        <template v-if="paymentResult?.status === 'REVIEW_REQUIRED'">
          <h3>지급 전에 함께 정할 내용</h3>
          <p class="payment-prompt">{{ paymentNext || paymentResult.question }}</p>
          <details v-if="paymentNext" class="detail">
            <summary>AI가 작성한 질문 원문</summary>
            <p>{{ paymentResult.question }}</p>
          </details>
          <h3>법령을 참고하기 전에 확인해 주세요</h3>
          <template v-if="paymentNext && /결재|지급 기일/.test(paymentResult.application ?? '')">
            <p>계약서에 적힌 조건을 충족한 날과 실제 입금 예정일을 확인해 주세요. 내부 결재가 필요하다면 그 기간도 고려해 주세요.</p>
            <details class="detail"><summary>검토 항목 원문</summary><p>{{ paymentResult.application }}</p></details>
          </template>
          <p v-else>{{ paymentResult.application }}</p>
          <template v-if="paymentResult.crossReference !== undefined">
            <p>작업을 완성하면 그 결과에 대해 대금을 지급하기로 한 계약인지 확인해 주세요. 도급 계약에 해당하는지는 전문가와 확인하세요.</p>
            <details v-if="paymentResult.crossReference" class="detail">
              <summary>함께 확인할 조문 · 민법 제665조 제2항 · {{ paymentResult.crossReference.law.effective_on }} 시행</summary>
              <p class="article-text">{{ paymentResult.crossReference.text }}</p>
              <a class="article-text" :href="paymentResult.crossReference.law.source_url" target="_blank" rel="noopener noreferrer">공식 출처 ↗</a>
            </details>
            <p v-else role="status">이 조문에서 가리키는 다른 조문의 내용을 같은 기준일로 확인하지 못했어요. 적용 여부는 전문가와 확인해 주세요.</p>
          </template>
          <h3>AI가 참고한 조문</h3>
          <details v-for="item in paymentResult.excerpts" :key="item.law.citation_id + item.locator" class="detail">
            <summary>{{ item.law.law_name }} 제{{ item.law.article_no }}조{{ item.law.article_branch ? '의' + item.law.article_branch : '' }}{{ item.label }} · {{ item.law.effective_on }} 시행</summary>
            <p v-if="item.law.article_effective_on && item.law.article_effective_on !== item.law.effective_on" class="article-text">조문 시행일 {{ item.law.article_effective_on }}</p>
            <p class="article-text">{{ item.text }}</p>
            <a class="article-text" :href="item.law.source_url" target="_blank" rel="noopener noreferrer">공식 출처 ↗</a>
          </details>
          <p class="subtle">법률 적용 여부는 전문가 확인이 필요해요. 계약 내용은 변경되지 않아요.</p>
        </template>
      </section>
      <section v-if="clausesEnabled" class="clause-checks">
        <h3>조항별 확인 질문</h3>
        <p class="subtle">검토 결과는 초안에 자동으로 반영되지 않아요.</p>
        <p v-if="clauseError" role="alert" class="error-message">{{ clauseError }}</p>
        <details v-for="task in clauseTasks.filter(t=>result?.payment || t==='WORK_SCOPE')" :key="task" class="detail">
          <summary>{{ clauseLabels[task] }} <span class="count">{{ !result.clauseSources[task].trim() ?
            (task==='PRIVACY' && findings.some(f=>f.topic==='GAP_PRIVACY') ? '추가 조건 제안 있음' : '검토할 원문 없음') :
            activeClause===task ? '검토 중' : clauseResults[task]?.status==='HELD' || clauseResults[task]?.status==='NO_MATCH' ? '보류' :
            clauseResults[task]?.status==='FACT_ONLY' ? '계약 조건만 확인' : clauseResults[task] ? '확인 필요' : '' }}</span></summary>
          <div v-if="result.clauseSources[task].trim()" class="clause-content">
            <div v-if="task === 'ACCEPTANCE' && result.inspection" class="clause-original">
              <div v-for="criterion in result.inspection.criteria" :key="criterion.criterionId">
                <strong>{{ displayText(criterion.title) }}</strong>
                <div>{{ criterion.method }} → {{ displayText(criterion.expectedResult) }}</div>
              </div>
            </div>
            <p v-else class="clause-original">{{ result.clauseSources[task] }}</p>
            <button v-if="!clauseResults[task]" type="button" class="button secondary"
              :disabled="!valid || busy || batch || paymentBusy || !!activeClause" @click="reviewClause(task)">
              {{ activeClause===task ? '검토 중…' : clauseLabels[task]+' 검토' }}
            </button>
            <p v-else-if="clauseResults[task]?.status==='NO_MATCH'" role="status">검토할 문구를 확인하지 못해 AI를 호출하지 않았어요. 원문을 직접 확인해 주세요.</p>
            <p v-else-if="clauseResults[task]?.status==='HELD'" role="status">저장된 내용만으로는 무엇을 확인해야 할지 판단하기 어려워요. 이 조항의 원문을 함께 읽어 보세요.</p>
            <template v-else>
              <strong role="status">{{ clauseResults[task]?.question }}</strong>
              <p class="subtle">{{ clauseResults[task]?.reason }}</p>
              <details v-if="clauseResults[task]?.law" class="detail">
                <summary>참고 조문 · {{ clauseResults[task]?.law?.law_name }} 제{{ clauseResults[task]?.law?.article_no }}조{{ clauseResults[task]?.label }} · {{ clauseResults[task]?.law?.effective_on }} 시행</summary>
                <p class="article-text">{{ clauseResults[task]?.text }}</p>
                <p v-if="clauseResults[task]?.law?.article_effective_on && clauseResults[task]?.law?.article_effective_on !== clauseResults[task]?.law?.effective_on" class="article-text">조문 시행일 {{ clauseResults[task]?.law?.article_effective_on }}</p>
                <a class="article-text" :href="clauseResults[task]?.law?.source_url" target="_blank" rel="noopener noreferrer">공식 출처 ↗</a>
              </details>
            </template>
          </div>
          <p v-else class="article-text">이 조항은 검토할 원문이 없어 AI를 호출하지 않았어요. 위의 추가 제안과 별도 합의 내용을 확인해 주세요.</p>
        </details>
      </section>
      <div v-if="result.unresolved.length" class="unresolved">
        <h3>아직 합의가 필요한 내용</h3>
        <ul><li v-for="key in result.unresolved" :key="key">{{ unresolvedLabel(key, result.items) }}</li></ul>
      </div>
      <div class="laws-heading"><h3>주제별 참고 조문</h3><span>{{ result.asOfKst }} 시행 기준</span></div>
      <p class="subtle">아래 조문이 이 계약에 실제로 적용되는지는 전문가와 확인해 주세요.</p>
      <div class="topics">
        <details v-for="topic in result.topics" :key="topic.topic" class="detail topic">
          <summary><span>{{ topicLabels[topic.topic] }}</span><span class="count">{{ guides[topic.topic] ? '적용 조건 확인' : !topic.candidates.length ? '관련 조문 없음' : guides[topic.topic] === null ? '원문 확인 필요' : `후보 ${topic.candidates.length}개` }}</span></summary>
          <div v-if="guides[topic.topic]" class="condition-guide">
            <strong>{{ guides[topic.topic]?.question }}</strong>
            <p>{{ guides[topic.topic]?.limit }}</p>
            <details v-for="source in guides[topic.topic]?.sources" :key="source.law.citation_id" class="citation">
              <summary>{{ source.law.law_name }} 제{{ source.law.article_no }}조{{ source.passages.map(p=>p.label).filter(Boolean).join('·') }}
                <span>{{ displayText(source.law.title) }} · {{ source.law.effective_on }} 시행</span>
              </summary>
              <p v-for="passage in source.passages" :key="passage.label" class="article-text">{{ passage.text }}</p>
              <a class="article-text" :href="source.law.source_url" target="_blank" rel="noopener noreferrer">공식 출처 ↗</a>
            </details>
          </div>
          <p v-else-if="guides[topic.topic] === null" class="subtle">법령 기준일이나 조문 원문을 확인하지 못해 적용 조건을 안내하기 어려워요.</p>
          <p v-else-if="!topic.candidates.length" class="subtle">연결된 조문이 없어요.</p>
          <template v-else>
          <details v-for="candidate in topic.candidates" :key="candidate.citation_id" class="citation">
            <summary><strong>{{ candidate.law_name }} 제{{ candidate.article_no }}조{{ candidate.article_branch ? `의${candidate.article_branch}` : '' }}</strong><span v-if="candidate.title">{{ displayText(candidate.title) }}</span></summary>
            <div class="citation-meta"><span>시행일 {{ candidate.effective_on }}<template v-if="candidate.article_effective_on && candidate.article_effective_on !== candidate.effective_on"> · 조문 시행일 {{ candidate.article_effective_on }}</template></span><a :href="candidate.source_url" target="_blank" rel="noopener noreferrer">공식 출처 ↗</a></div>
            <p v-for="fragment in candidate.fragments" :key="fragment.locator" class="article-text">{{ fragment.original_text }}</p>
          </details>
          </template>
        </details>
      </div>
      </details>
    </template>
  </section>
</template>

<style scoped>
.contract-ai { padding:24px; color:var(--ink); min-width:0; }
.review-head,.review-title,.batch-toolbar { display:flex; align-items:center; gap:8px; flex-wrap:wrap; }
.review-head { justify-content:space-between; gap:16px; }
.review-title > svg { color:var(--accent); }
.review-title h2 { margin:0; font-size:1.22rem; letter-spacing:-.035em; }
.batch-toolbar:empty { display:none }
.progress { display:grid; grid-template-columns:1fr auto; gap:8px; margin:18px 0 8px; font-size:.9rem; }
.progress span { color:var(--muted); font-variant-numeric:tabular-nums; }
.progress progress { grid-column:1/-1; display:block; width:100%; height:5px; appearance:none; border:none; border-radius:6px; overflow:hidden; background:var(--selected); accent-color:var(--primary); }
.progress progress::-webkit-progress-bar { background:var(--selected); }
.progress progress::-webkit-progress-value { background:var(--primary); border-radius:6px; }
.progress progress::-moz-progress-bar { background:var(--primary); }
.contract-ai .review-sources { margin:0; border:0; border-top:1px solid var(--border); border-radius:0; }
.contract-ai .review-sources > summary { color:var(--muted); font-size:.89rem; padding:16px 0 4px; }
.contract-ai .review-sources[open] > summary { color:var(--ink); }
@media (max-width:530px) {
  .batch-toolbar { flex:1 0 100%; }
  .batch-toolbar button { flex:auto; }
}
h3 { margin: 0; font-size: 1rem; }
.ai-heading p, .subtle { margin: 0; color: #5d6470; font-size: .9rem; line-height: 1.6; }
.notice, .error-message { margin: 16px 0; border-radius: 6px; padding: 12px 14px; line-height: 1.6; font-size: .9rem; }
.notice { background: #f3f5f7; color: #414956; }
.error-message { background: #fff1f0; color: #9b2620; }
.facts-grid { display: grid; grid-template-columns: repeat(3,minmax(0,1fr)); border: 1px solid #dfe3e8; border-radius: 8px; margin: 16px 0; }
.facts-grid div { padding: 14px; min-width: 0; }
.facts-grid div + div { border-left: 1px solid #dfe3e8; }
.facts-grid span { display: block; color: #606975; font-size: .83rem; margin-bottom: 7px; }
.facts-grid strong { font-size: 1rem; overflow-wrap: anywhere; }
.payment-check { margin: 16px 0; padding: 16px; border: 1px solid #dfe3e8; border-radius: 8px; overflow-wrap:anywhere; }
.payment-check p { line-height: 1.65; font-size: .92rem; }
.payment-check .clause { white-space: pre-wrap; }
.calculation { display:grid; grid-template-columns:minmax(0,1fr) auto minmax(5em,auto); gap:10px; border-top:1px solid #e5e8ed; padding:10px 14px; font-size:.88rem; text-align:right; font-variant-numeric:tabular-nums }
.calculation > :first-child { text-align:left; overflow-wrap:anywhere }
.calculation:last-child { background:#f5f7fa }
.clause-content { padding: 0 14px 14px; overflow-wrap: anywhere; line-height: 1.6; }
.clause-original > div + div { margin-top: 10px; }
.clause-original { overflow-wrap: anywhere; white-space: pre-wrap; padding: 10px 12px; background: #f5f7fa; border-radius: 6px; font-size: .92rem; }
.date-check { color: #795106; }
.payment-prompt { line-height: 1.7; padding: 12px 16px; background: var(--soft); border-radius: 8px; word-break: keep-all; overflow-wrap: anywhere; }
.unresolved { padding: 16px; border: 1px solid #e6c783; border-radius: 8px; background: #fffaf0; margin: 16px 0; }
.unresolved h3 { color: #795106; }
.unresolved ul { margin: 8px 0 0; padding-left: 20px; line-height: 1.7; font-size: .9rem; }
.detail { border: 1px solid #dfe3e8; border-radius: 7px; margin: 10px 0; background: #fff; }
summary { cursor: pointer; padding: 12px 14px; font-weight: 600; }
summary:focus-visible, a:focus-visible { outline: 2px solid #496dca; outline-offset: 2px; }
.requirement { padding: 12px 14px; border-top: 1px solid #e5e8ed; }
.requirement p { white-space: pre-wrap; overflow-wrap: anywhere; color: #444b57; font-size: .9rem; line-height: 1.65; margin: 8px 0 0; }
.source-pair { display:grid; grid-template-columns:repeat(auto-fit,minmax(min(100%,225px),1fr)); gap:10px; }
.source-pair > div { padding:12px; background:#f6f7f9; border-radius:6px; overflow-wrap:anywhere; }
.source-pair small { display:block; color:#545f70; margin-bottom:6px; }
.source-pair .source-different { background:#fff8e9; }
.source-different small { color:#865305; }
.answer strong { margin-right:6px; }
.inspection { overflow-wrap:anywhere; }
.inspection dl { font-size:.9rem; line-height:1.6; margin:0; }
.inspection dt { color:#545f70; }
.inspection dd { margin:0; white-space:pre-wrap; }
.inspection-period { display:flex; gap:12px 28px; flex-wrap:wrap; background:#f6f7f9; padding:12px 14px; }
.inspection-period dd { font-weight:600; }
.inspection .inspection-fields { display:grid; grid-template-columns:auto minmax(0,1fr); gap:6px 16px; margin-top:10px; }
.laws-heading { display: flex; align-items: baseline; justify-content: space-between; gap: 12px; flex-wrap: wrap; margin: 21px 0 7px; }
.laws-heading span, .count { color: #5d6470; font-size: .82rem; font-weight: 400; }
.topics { display: grid; grid-template-columns: repeat(2,minmax(0,1fr)); gap: 8px; align-items: start; margin-top: 12px; }
.topic { margin: 0; }
.condition-guide { font-size:.9rem; line-height:1.6; overflow-wrap:anywhere; }
.condition-guide > strong { display:block; padding:2px 14px; }
.condition-guide > p { margin:4px 14px 12px; color:#444b57; }
.condition-guide a { display:inline-block; padding-bottom:12px; }
.topic > summary { display: list-item; }
.count { margin-left: 8px; }
.topic > p { padding: 0 14px 12px; }
.citation { border-top: 1px solid #e5e8ed; }
.citation summary { font-size: .86rem; line-height: 1.65; }
.citation summary span { display: block; color: #555e6c; font-weight: 400; }
.citation-meta { display: flex; gap: 10px; align-items: center; flex-wrap: wrap; justify-content: space-between; padding: 0 14px 8px; font-size: .78rem; color: #5d6470; }
.citation-meta a { color: #2b54a1; }
.article-text { margin: 0; padding: 6px 14px; white-space: pre-wrap; overflow-wrap: anywhere; line-height: 1.6; font-size: .85rem; }
@media (max-width: 650px) { .contract-ai { padding: 16px; } .facts-grid, .topics { grid-template-columns: 1fr; } .facts-grid div + div { border-left: 0; border-top: 1px solid #dfe3e8; } }
</style>

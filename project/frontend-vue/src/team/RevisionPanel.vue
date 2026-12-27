<script setup lang="ts">
import DateInput from './DateInput.vue'
import { displayText } from "./display-label"
import RefreshAction from "./RefreshAction.vue"
import SectionLinks from './SectionLinks.vue'
import HelpTip from "./HelpTip.vue"
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import { useAuthStore } from './auth-store'
import { ApiError, createChangeDraft, currentAgreement, editWorkRequest, post } from './change-api'
import type { Agreement, ChangeDraftInput, ChangeRequest, Job } from './change-api'
import { decideProposal, submitProposal } from './intake-api'
import type { Proposal } from './intake-api'
import { normalizeContractIds } from './contract-types'
import { allPages } from './recruitment'
import { labels, signedWon } from './contract-format'
import ChangeFeedback from './ChangeFeedback.vue'
import ContractPreview from './ContractPreview.vue'
import RevisionComparison from './RevisionComparison.vue'
import RevisionDraftForm from './RevisionDraftForm.vue'
import WorkRequestWorkflow from './WorkRequestWorkflow.vue'

const props = defineProps<{
  workspace: string; client: boolean; agreement: Agreement; archived: boolean; phase?: string
  initialRequest?: string; initialProposal?: string
}>()
const emit = defineEmits<{ refresh: []; pendingProposal: [proposal: Proposal | null] }>()
const auth = useAuthStore()
const actorId = computed(() => auth.member?.memberId)
const panel = ref<HTMLElement>()
const workflow = ref<HTMLElement>()
const aiReview = ref<{ requestId: string; version: number; job: Job } | null>(null)
const currentAiReview = computed(() => aiReview.value?.requestId === request.value?.workRequestId
  && aiReview.value?.version === request.value?.rowVersion ? aiReview.value?.job : undefined)
function rememberAnalysis(job: Job | null) {
  const row = request.value
  aiReview.value = row && job ? { requestId: row.workRequestId, version: row.rowVersion, job } : null
}
const requests = ref<ChangeRequest[]>([])
const history = ref<Proposal[]>([])
const selected = ref('')
const openedProposal = ref('')
let initialSelection = true
const request = computed(() => requests.value.find(r => r.workRequestId === selected.value))
const versions = computed(() => history.value.filter(p => p.contract.terms.change?.workRequestId === selected.value))
const current = computed(() => versions.value[0])
const historical = computed(() => versions.value.slice(1).find(p => p.proposalId === openedProposal.value))
const pending = computed(() => history.value.some(p => p.status === 'PENDING' && p.basisCurrent))
const busy = ref(false)
const workflowBusy = ref(false)
const error = ref('')
const consent = ref(false)
const expiry = ref('')
const editing = ref(false)
const requestEdit = ref<{ description: string; desiredBy: string; targetRequirementIds: string[] } | null>(null)
const closed = computed(() => ['CLOSED_EARLY', 'CLOSED_NORMAL', 'NEGOTIATION_CLOSED'].includes(props.phase ?? ''))
const active = computed(() => !props.archived && request.value?.basisCurrent &&
  request.value.baseRevisionId === props.agreement.revisionId)
watch(() => !historical.value && active.value && current.value?.status === 'PENDING' && current.value.basisCurrent &&
  current.value.contract.terms.change?.baseSnapshotHash === props.agreement.snapshotHash ? current.value : null,
  proposal => emit('pendingProposal', proposal), { immediate: true })
const canEditRequest = computed(() => props.client && active.value && !pending.value
  && !request.value?.originInspectionId && ['WAITING', 'DISCUSSING'].includes(request.value?.status ?? ''))
const workflowWritable = computed(() => !props.archived && ['DEVELOPING', 'REVIEWING', 'REVIEW_ACCEPTED'].includes(props.phase ?? '')
  && request.value?.baseRevisionId === props.agreement.revisionId)
const counterSource = computed(() => {
  const latest = current.value
  if (!latest || !actorId.value) return undefined
  let source: Proposal | undefined
  if (latest.status === 'REJECTED' && latest.responderId === actorId.value) source = latest
  else if (latest.proposerId === actorId.value && ['DRAFT', 'STALE', 'REJECTED', 'WITHDRAWN'].includes(latest.status)) {
    const sourceId = latest.contract.terms.change?.counterProposalId
    source = versions.value.find(item => item.proposalId === sourceId && item.status === 'REJECTED'
      && item.responderId === actorId.value)
  }
  return source?.contract.terms.change?.requestVersion === request.value?.rowVersion ? source : undefined
})
const counterSeed = computed(() => {
  if (!counterSource.value) return undefined
  const latest = current.value
  if (latest?.proposerId === actorId.value && latest?.contract.terms.change?.counterProposalId === counterSource.value.proposalId) return latest
  return counterSource.value
})
const canDraft = computed(() => active.value && !pending.value && !request.value?.originInspectionId
  && (!props.client || !!counterSource.value) && ['CHANGE', 'UNKNOWN'].includes(request.value?.kind ?? ''))
const status: Record<string,string> = {
  WAITING: '요청 등록', DISCUSSING: '협의 중', IN_PROGRESS: '계약 반영', CANCELED: '요청 취소',
  AWAITING_CHECK: '의뢰인 확인 대기', DONE: '완료',
}
function workingCorrection(row: ChangeRequest) {
  return row.kind === 'CORRECTION' && row.status === 'IN_PROGRESS' && !row.originInspectionId
    && !history.value.some(p => p.status === 'APPROVED' && p.contract.terms.change?.workRequestId === row.workRequestId)
}
function requestStatus(row: ChangeRequest) {
  return workingCorrection(row) ? '보완 작업 중' : status[row.status] ?? row.status
}
const canAnalyze = computed(() => Boolean(props.client && props.phase === 'DEVELOPING' && active.value && !closed.value
  && !request.value?.originInspectionId && ['WAITING', 'DISCUSSING'].includes(request.value?.status ?? '')))
const actionNote = computed(() => {
  const row = request.value, proposal = current.value
  if (!row) return ''
  if (closed.value || props.archived) return '보관된 기록이에요.'
  if (proposal?.status === 'APPROVED') return '현재 계약에 반영됐어요.'
  if (proposal?.status === 'PENDING') {
    if (!active.value || !proposal.basisCurrent) return '계약이 바뀌었어요. 새 조건을 기준으로 논의해 주세요.'
    if (proposal.responderId === actorId.value && proposal.canAccept) return '변경 조건을 확인하고 응답해 주세요.'
    if (proposal.proposerId === actorId.value) return '상대방의 응답을 기다리고 있어요.'
    return '아직 답할 수 있는지 다시 확인해 주세요.'
  }
  if (proposal?.status === 'DRAFT' && active.value && proposal.basisCurrent) return '바뀐 조건을 확인하고 상대방에게 개정안을 보내세요.'
  if (canDraft.value) return counterSource.value ? '수정할 조건을 제안해 주세요.' : '변경할 금액과 작업 범위를 작성해 주세요.'
  if (workingCorrection(row) && active.value) return props.client ? '개발자가 보완 작업을 시작했어요.' : '작업을 마치면 보완 결과를 등록해 주세요.'
  if (row.status === 'AWAITING_CHECK') return props.client ? '개발자가 제출한 보완 결과를 확인해 주세요.' : '개발자가 보완한 내용을 의뢰인이 확인할 차례예요.'
  if (!active.value) return '이 요청의 이력을 확인할 수 있어요.'
  if (props.client && ['CHANGE', 'UNKNOWN'].includes(row.kind)) return '개발자의 제안을 기다리고 있어요.'
  return 'AI 의견과 관련 계약 조항을 보고 요청 내용을 논의해 주세요.'
})
function latestProposal(row: ChangeRequest) {
  return history.value.find(item => item.contract.terms.change?.workRequestId === row.workRequestId)
}
function selectRequest(row: ChangeRequest) {
  selected.value = row.workRequestId
  chooseRequest()
}
function proposalAmount(row: ChangeRequest) {
  const proposal = latestProposal(row)
  const change = proposal?.contract.terms.change
  return proposal?.status === 'PENDING' && proposal.basisCurrent && change?.baseSnapshotHash === props.agreement.snapshotHash
    ? signedWon(proposal.contract.amountWon - props.agreement.contract.amountWon) : undefined
}

let attempt: { signature: string; key: string } | undefined
function key(...values: unknown[]) {
  const signature = JSON.stringify(values)
  if (attempt?.signature !== signature) attempt = { signature, key: crypto.randomUUID() }
  return attempt.key
}
function reset() {
  consent.value = editing.value = false
  requestEdit.value = null
  expiry.value = ''
  attempt = undefined
}
function chooseRequest() {
  aiReview.value = null
  openedProposal.value = ''
  initialSelection = false
  reset()
}
async function load() {
  const path = '/workspaces/' + props.workspace
  const [rows, proposals, basis] = await Promise.all([
    allPages<ChangeRequest>(path + '/work-requests'), allPages<Proposal>(path + '/proposals'),
    currentAgreement(props.workspace),
  ])
  if (basis.snapshotHash !== props.agreement.snapshotHash) {
    emit('refresh')
    return
  }
  requests.value = rows
  history.value = proposals.map(normalizeContractIds).filter(p => p.contract.terms.change && (p.status !== 'DRAFT' || p.proposerId === actorId.value))
  if (initialSelection && (props.initialRequest || props.initialProposal)) {
    const opened = history.value.find(p => p.proposalId === props.initialProposal)
    const targetId = opened?.contract.terms.change?.workRequestId ?? props.initialRequest
    if (!targetId || !rows.some(r => r.workRequestId === targetId) || (props.initialProposal && !opened)) {
      throw new ApiError(404, 'RESOURCE_NOT_FOUND')
    }
    selected.value = targetId
    openedProposal.value = opened?.proposalId ?? ''
    initialSelection = false
    await nextTick()
    panel.value?.focus()
  }
  if (!request.value) {
    const actionable = history.value.find(p => p.status === 'PENDING' && p.basisCurrent && p.responderId === actorId.value && p.canAccept)
    const target = actionable?.contract.terms.change?.workRequestId
    selected.value = rows.find(r => r.workRequestId === target)?.workRequestId ?? rows.find(r => r.basisCurrent)?.workRequestId ?? rows[0]?.workRequestId ?? ''
  }
  reset()
}
async function act(task: () => Promise<void>) {
  if (busy.value) return
  busy.value = true
  error.value = ''
  try { await task() }
  catch (e) {
    consent.value = false
    const code = e instanceof ApiError ? e.code : ''
    error.value = ({
      VALIDATION_FAILED: '변경 후 금액과 기간, 작업 범위와 검수 조건을 확인해 주세요.',
      RESOURCE_NOT_FOUND: '알림에 연결된 변경 요청이나 계약안을 열 수 없어요.',
    } as Record<string, string>)[code] ?? '제출한 내용이나 응답 기한이 바뀌었을 수 있어요. 다시 확인해 주세요.'
  } finally { busy.value = false }
}
function create(r: ChangeRequest, input: ChangeDraftInput) {
  if (!canDraft.value) return
  return act(async () => {
    await createChangeDraft(r, input, key('create', r.workRequestId, r.rowVersion, r.stateEpoch, input))
    await load()
  })
}
function respond(p: Proposal, action: 'submit' | 'withdraw' | 'accept' | 'reject') {
  if (!active.value || !p.basisCurrent || current.value !== p) return
  if ((action === 'accept' || action === 'submit') && !consent.value) return
  return act(async () => {
    if (action === 'submit') {
      if (!(Date.parse(expiry.value) > Date.now())) {
        error.value = '응답 기한을 지금보다 늦게 정해 주세요.'
        return
      }
      await submitProposal(p, new Date(expiry.value).toISOString(), key(action,p.proposalId,p.snapshotHash,expiry.value))
    } else {
      await decideProposal(p, action, key(action,p.proposalId,p.snapshotHash))
    }
    reset()
    if (action === 'accept') emit('refresh')
    else await load()
  })
}
function saveRequest(r: ChangeRequest) {
  const form = requestEdit.value
  if (!canEditRequest.value || !form?.description.trim()) return
  const description = form.description.trim()
  const desiredBy = form.desiredBy || null
  return act(async () => {
    const targets = [...form.targetRequirementIds]
    await editWorkRequest(r, description, desiredBy, key('edit', r.workRequestId, r.rowVersion, description, desiredBy, targets), targets)
    emit('refresh')
  })
}

function cancel(r: ChangeRequest) {
  return act(async () => {
    await post('/work-requests/' + r.workRequestId + '/cancel', { expectedVersion: r.rowVersion },
      key('cancel',r.workRequestId,r.rowVersion))
    emit('refresh')
  })
}
onMounted(() => act(load))
</script>

<template>
  <section ref="panel" class="panel fields revision-list" tabindex="-1" aria-label="변경 협의와 개정 계약">

    <p v-if="error" role="alert">{{ error }}</p>
    <fieldset :disabled="busy || workflowBusy" class="fields">
      <div class="request-list-head workflow-bar"><h2>{{ client ? '보낸 요청' : '받은 요청' }} <small>{{ requests.length }}건</small></h2><RefreshAction label="요청 목록 새로고침" @reload="act(load)" /></div>
      <p v-if="!requests.length && !busy">아직 변경 요청이 없어요.</p>
      <div v-if="requests.length > 1" class="request-list" role="group" aria-label="변경 요청 선택">
        <button v-for="r in requests" :key="r.workRequestId" type="button" class="request-choice" :aria-pressed="selected === r.workRequestId" @click="selectRequest(r)">
          <span class="request-choice-text"><span class="badge" :data-state="r.status === 'CANCELED' ? 'CANCELED' : ['IN_PROGRESS', 'DONE'].includes(r.status) && !workingCorrection(r) ? 'COMPLETE' : 'PENDING'">{{ requestStatus(r) }}</span><strong>{{ displayText(r.description.length > 32 ? r.description.slice(0,32) + '…' : r.description) }}</strong></span>
          <span v-if="proposalAmount(r) !== undefined" class="request-price">제안 {{ proposalAmount(r) }}<small>합의 전</small></span>
        </button>
      </div>
      <article v-if="historical" class="fields">
        <RevisionComparison :key="historical.proposalId + ':' + historical.snapshotHash" :revision="historical" :agreement="agreement" />
        <ContractPreview :proposal="historical" />
        <button type="button" @click="openedProposal = ''">최근 개정안 보기</button>
      </article>
      <template v-else-if="request">
        <SectionLinks v-if="!requestEdit && !editing" :sections="[
          ['revision-request','요청 내용',true],
          ['revision-comparison','변경 전후',current?.contract.terms.change],
          ['revision-feedback','AI 검토',!request.originInspectionId],
          ['revision-proposal','개정 계약안',current?.contract.terms.change],
          ['revision-workflow','요청 처리',!request.originInspectionId],
        ]" />
        <div id="revision-request" tabindex="-1" class="request-context"><div><span class="badge" :data-state="request.status === 'CANCELED' ? 'CANCELED' : ['IN_PROGRESS', 'DONE'].includes(request.status) && !workingCorrection(request) ? 'COMPLETE' : 'PENDING'">{{ requestStatus(request) }}</span><h3 v-if="request.originInspectionId">검수 후 수정</h3></div><HelpTip v-if="actionNote" label="현재 단계">{{ actionNote }}</HelpTip></div>
        <form v-if="requestEdit" class="fields" @submit.prevent="saveRequest(request)">
          <label>요청 내용<textarea v-model="requestEdit.description" rows="4" maxlength="4000" required /></label>
          <label>희망 처리일<DateInput aria-label="희망 처리일" v-model="requestEdit.desiredBy" type="date" /></label>
          <fieldset v-if="agreement.contract.items.length" class="fields">
            <legend>관련 계약 항목 (선택)</legend>
            <label v-for="item in agreement.contract.items" :key="item.requirementId" class="inline">
              <input v-model="requestEdit.targetRequirementIds" type="checkbox" :value="item.requirementId"> {{ item.name }}
            </label>
          </fieldset>
          <div class="actions">
            <button class="primary" type="submit" :disabled="!requestEdit.description.trim()">수정 저장</button>
            <button type="button" @click="requestEdit = null">닫기</button>
          </div>
        </form>
        <template v-else>
          <div class="request-message">
            <div class="request-header">
              <strong>{{ client ? '내 요청' : '의뢰인 요청' }}</strong>
              <div class="actions request-edit-actions">
                <button v-if="canEditRequest" type="button" @click="requestEdit = { description: request.description, desiredBy: request.desiredBy ?? '', targetRequirementIds: [...request.targetRequirementIds] }">요청 수정</button>
                <button v-if="client && !archived && !closed && !request.originInspectionId && (['WAITING', 'DISCUSSING'].includes(request.status)
                  || (request.kind === 'CORRECTION' && (request.status === 'AWAITING_CHECK' || workingCorrection(request)) && request.baseRevisionId !== agreement.revisionId))"
                  type="button" class="danger-outline" @click="cancel(request)">요청 취소</button>
              </div>
            </div>
            <p class="requested-work">{{ displayText(request.description) }}</p>
          </div>
          <p v-if="request.desiredBy" class="muted">희망 처리일 {{ request.desiredBy }}</p>
          <div v-if="request.targetRequirementIds.length" class="request-targets">
            <strong>{{ request.kind === 'CORRECTION' ? '보완할 계약 항목' : '관련 계약 항목' }}</strong>
            <ul class="related-items">
              <li v-for="id in request.targetRequirementIds" :key="id">
                {{ displayText(agreement.contract.items.find(item => item.requirementId === id)?.name ?? agreement.contract.items.find(item => item.requirementId === id)?.title ?? '계약 항목 #' + id) }}
              </li>
          </ul>
          </div>
          <p v-if="!closed && request.baseRevisionId !== agreement.revisionId" class="muted">이 요청은 이전 계약을 기준으로 작성됐어요.</p>
        </template>
        <article id="revision-comparison" tabindex="-1" v-if="current && current.contract.terms.change && !editing" class="proposal-card fields">
          <div class="proposal-heading"><h3>개정 계약안</h3><span class="badge" :data-state="current.status === 'APPROVED' ? 'COMPLETE' : current.status === 'PENDING' ? 'PENDING' : ['REJECTED','WITHDRAWN'].includes(current.status) ? 'CANCELED' : undefined">{{ labels[current.status] ?? current.status }}</span></div>
          <p v-if="current.expiresAt && current.status === 'PENDING'" class="muted">응답 기한 {{ new Date(current.expiresAt).toLocaleString('ko-KR', { timeZone: 'Asia/Seoul' }) }}</p>
          <p v-if="current.contract.terms.change.counterProposalId" class="muted">개정안 #{{ current.contract.terms.change.counterProposalId }}에 대한 수정안</p>
          <RevisionComparison :key="current.proposalId + ':' + current.snapshotHash" :revision="current" :agreement="agreement" />
        </article>
        <ChangeFeedback id="revision-feedback" tabindex="-1" v-show="!editing" v-if="!requestEdit && !request.originInspectionId" :key="request.workRequestId + ':' + request.rowVersion + ':' + agreement.revisionId"
          :request="request" :agreement="agreement" :can-start="canAnalyze" :client="client" :can-review="workflowWritable"
          @result="rememberAnalysis" @review="workflow?.focus()" />
        <section id="revision-proposal" tabindex="-1" v-if="current && current.contract.terms.change && !editing" class="proposal-actions fields">
          <ContractPreview :proposal="current" />
          <template v-if="active && current.basisCurrent && current.contract.terms.change.baseSnapshotHash === agreement.snapshotHash">
            <form v-if="current.proposerId === actorId && current.status === 'DRAFT' && !pending" class="fields" @submit.prevent="respond(current,'submit')">
              <label>응답 기한<DateInput aria-label="응답 기한" v-model="expiry" type="datetime-local" required /></label>
              <label><input v-model="consent" type="checkbox"> 개정안 전체를 확인하고 이 버전으로 제출합니다.</label>
              <button class="primary" :disabled="!consent">개정안 제출</button>
            </form>
            <template v-if="current.responderId === actorId && current.canAccept">
              <label><input v-model="consent" type="checkbox"> 변경 조건과 개정안 전체를 확인하고 이 버전에 동의합니다.</label>
              <button class="primary" :disabled="!consent" @click="respond(current,'accept')">동의하고 개정 계약 확정</button>
              <button @click="respond(current,'reject')">개정안 거절</button>
            </template>
            <button v-if="current.proposerId === actorId && current.status === 'PENDING'" @click="respond(current,'withdraw')">개정안 철회</button>
          </template>
        </section>
        <div v-if="!requestEdit && !request.originInspectionId" id="revision-workflow" v-show="!editing" ref="workflow" tabindex="-1">
        <WorkRequestWorkflow
          :key="request.workRequestId + ':' + request.rowVersion" :request="request" :client="client"
          :writable="workflowWritable" @updated="act(load)" @busy="workflowBusy = $event" />
        </div>
        <template v-if="canDraft">
          <button v-if="!editing" type="button" class="primary" @click="editing = true; consent = false">{{ counterSource ? '수정안 작성' : '개정안 작성' }}</button>
          <RevisionDraftForm v-else :agreement="agreement" :counter-seed="counterSeed" :counter-proposal-id="counterSource?.proposalId" :ai-review="currentAiReview"
            @save="create(request, $event)" @cancel="reset" />
        </template>
        <div v-if="versions.length > 1" class="actions">
          <button v-for="(prior,i) in versions.slice(1)" :key="prior.proposalId" type="button"
            @click="openedProposal = prior.proposalId">이전 개정안 {{ versions.length-1-i }}차 · {{ labels[prior.status] }}</button>
        </div>
      </template>
    </fieldset>
  </section>
</template>

<style scoped>
fieldset { min-width: 0; padding: 0; border: 0; }
select, input:not([type=checkbox]), textarea { width: 100%; min-width: 0; padding: .6rem; font: inherit; }
label { display: grid; gap: .4rem; }
label:has(input[type=checkbox]) { display: flex; align-items: center; }
.request-list-head, .proposal-heading, .request-context > div { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; justify-content: space-between; }
.request-list-head p, .proposal-heading h3, .request-context h3 { margin: 0; }
.request-list { display: grid; gap: 7px; max-height: 13rem; overflow: auto; padding: 2px; }
.request-list .request-choice { display: flex; align-items: center; justify-content: space-between; gap: 12px; width: 100%; min-width: 0; text-align: left; padding: 10px 12px; border: 1px solid var(--border); border-radius: 9px; }
.request-list .request-choice[aria-pressed="true"] { border-color: var(--accent); background: var(--accent-soft); }
.request-choice-text { display: grid; gap: 5px; min-width: 0; flex: 1; }
.request-choice-text strong { display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; overflow-wrap: anywhere; }
.request-price { display: grid; gap: 3px; color: var(--accent); font-weight: 700; font-size: 13px; text-align: right; overflow-wrap: anywhere; max-width: 45%; }
.request-price small { color: var(--muted); font-weight: 500; }
.request-context { border-top: 1px solid var(--border); padding-top: 14px; }
.request-context > div { justify-content: flex-start; }
.action-note { color: var(--ink); background: var(--soft); font-size: 14px; border-radius: 8px; padding: 11px 13px; margin: 9px 0 0; }
.proposal-actions { min-width: 0; padding: 13px; background: var(--soft); border-radius: 10px; }
.danger-outline { justify-self: start; }
.proposal-card { min-width: 0; border: 1px solid var(--border); border-radius: 13px; padding: clamp(14px, 2vw, 20px); }
.full-proposal { padding: 10px 12px; border: 1px solid var(--border); border-radius: 8px; }
.full-proposal[open] > summary { margin-bottom: 12px; }
.related-items { display:flex; flex-wrap:wrap; gap:8px; padding:0; margin:0; list-style:none; }
.related-items li { padding:5px 10px; border-radius:6px; color:var(--green-text); background:var(--green-soft); font-size:14px; }
.revision-list .request-context { border-top:1px solid var(--border); padding:16px 0 0; background:none; }
.request-context > div { justify-content:flex-start; }
.request-context .action-note { margin:10px 0 0; color:var(--muted); }
.revision-list .request-list-head h2 { margin:0; }
.revision-list fieldset.fields { gap:16px; }
.revision-list .request-list-head { justify-content:flex-start; gap:8px; }
.request-list-head h2 small { font-size:15px; color:var(--muted); }
.team-app .revision-list .request-choice-text .badge, .team-app .revision-list .request-context .badge { background:transparent; padding:0; font-size:14px; font-weight:600; color:var(--muted); }
.request-message .requested-work { font-size:17px; line-height:1.7; margin-top:8px; }
.request-header,.request-targets { display:flex; gap:10px 16px; align-items:center; flex-wrap:wrap; }
.request-header { justify-content:space-between; }
.request-header strong,.request-targets strong { font-size:14px; color:#365782; }
.request-header .request-edit-actions button { min-height:36px; font-size:14px; padding:6px 12px; }
</style>

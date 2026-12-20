<script setup lang="ts">
import { computed, nextTick, onMounted, ref } from 'vue'
import { useAuthStore } from './auth-store'
import { ApiError, createChangeDraft, currentAgreement, editWorkRequest, post } from './change-api'
import type { Agreement, ChangeDraftInput, ChangeRequest } from './change-api'
import { decideProposal, submitProposal } from './intake-api'
import type { Proposal } from './intake-api'
import { normalizeContractIds } from './contract-types'
import { allPages } from './recruitment'
import { labels } from './contract-format'
import ContractPreview from './ContractPreview.vue'
import RevisionComparison from './RevisionComparison.vue'
import RevisionDraftForm from './RevisionDraftForm.vue'
import WorkRequestWorkflow from './WorkRequestWorkflow.vue'

const props = defineProps<{
  workspace: string; client: boolean; agreement: Agreement; archived: boolean; phase?: string
  initialRequest?: string; initialProposal?: string; analysisBusy?: boolean
}>()
const emit = defineEmits<{ refresh: []; analyze: [request: ChangeRequest]; requestUpdated: [id: string] }>()
const auth = useAuthStore()
const actorId = computed(() => auth.member?.memberId)
const panel = ref<HTMLElement>()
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
  return row.status === 'IN_PROGRESS' && row.kind === 'CORRECTION' && !row.originInspectionId
    && !history.value.some(p => p.status === 'APPROVED' && p.contract.terms.change?.workRequestId === row.workRequestId)
}
function requestStatus(row: ChangeRequest) {
  return workingCorrection(row) ? '보완 작업 중' : status[row.status] ?? '상태 확인 필요'
}
function targetName(id: string) {
  const item = props.agreement.contract.items.find(item => item.requirementId === id)
  return item?.name || item?.title || '계약 항목 #' + id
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
  if (!request.value) selected.value = rows.find(r => r.basisCurrent)?.workRequestId ?? rows[0]?.workRequestId ?? ''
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
    } as Record<string, string>)[code] ?? '최신 변경 상태를 확인해 주세요. 제출된 내용이나 응답 기한이 바뀌었을 수 있어요.'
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
        error.value = '응답 기한은 현재 시각 이후로 정해 주세요.'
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
  <section ref="panel" class="panel fields" tabindex="-1" aria-label="변경 협의와 개정 계약">
    <h2>변경 협의와 개정 계약</h2>
    <p v-if="error" role="alert">{{ error }}</p>
    <fieldset :disabled="busy || workflowBusy || analysisBusy" class="fields">
      <button type="button" @click="act(load)">최신 변경 상태 확인</button>
      <p v-if="!requests.length && !busy">등록된 변경 요청이 없어요.</p>
      <label v-if="requests.length">변경 요청 선택
        <select v-model="selected" @change="chooseRequest">
          <option v-for="r in requests" :key="r.workRequestId" :value="r.workRequestId">
            요청 #{{ r.workRequestId }} · {{ requestStatus(r) }}
          </option>
        </select>
      </label>
      <details v-if="requests.length > 1 && !requestEdit" class="request-list">
        <summary>요청 내용 목록 보기</summary>
        <button v-for="r in requests" :key="r.workRequestId" type="button" :aria-pressed="selected === r.workRequestId"
          @click="selected = r.workRequestId; chooseRequest()">
          <strong>요청 #{{ r.workRequestId }} · {{ requestStatus(r) }}</strong>
          <span>{{ r.description }}</span>
        </button>
      </details>
      <div v-if="request && !requestEdit" class="request-overview">
        <strong>선택한 요청 내용</strong>
        <p class="preserve">{{ request.description }}</p>
      </div>
      <article v-if="historical" class="fields">
        <RevisionComparison :key="historical.proposalId + ':' + historical.snapshotHash" :revision="historical" :agreement="agreement" />
        <ContractPreview :proposal="historical" />
        <button type="button" @click="openedProposal = ''">최근 개정안 보기</button>
      </article>
      <template v-else-if="request">
        <form v-if="requestEdit" class="fields" @submit.prevent="saveRequest(request)">
          <label>요청 내용<textarea v-model="requestEdit.description" rows="4" maxlength="4000" required /></label>
          <label>희망 처리일<input v-model="requestEdit.desiredBy" type="date"></label>
          <fieldset v-if="agreement.contract.items.length" class="fields">
            <legend>관련 계약 항목 (선택)</legend>
            <label v-for="item in agreement.contract.items" :key="item.requirementId" class="inline">
              <input v-model="requestEdit.targetRequirementIds" type="checkbox" :value="item.requirementId"> {{ item.name || item.title || '계약 항목' }}
            </label>
          </fieldset>
          <div class="actions">
            <button class="primary" type="submit" :disabled="!requestEdit.description.trim()">수정 저장</button>
            <button type="button" @click="requestEdit = null">닫기</button>
          </div>
        </form>
        <template v-else>
          <p v-if="request.desiredBy" class="muted">희망 처리일 {{ request.desiredBy }}</p>
          <ul v-if="request.targetRequirementIds.length" aria-label="관련 계약 항목">
            <li v-for="id in request.targetRequirementIds" :key="id">
              {{ targetName(id) }}
            </li>
          </ul>
          <p v-if="!closed && request.baseRevisionId !== agreement.revisionId" class="muted">이 요청은 이전 계약을 기준으로 작성됐어요.</p>
          <div v-if="canEditRequest" class="actions">
            <button type="button" @click="requestEdit = { description: request.description, desiredBy: request.desiredBy ?? '', targetRequirementIds: [...request.targetRequirementIds] }">요청 수정</button>
            <button type="button" @click="emit('analyze',request)">AI 비교 보기</button>
          </div>
          <button v-if="client && !archived && !closed && !request.originInspectionId && (['WAITING', 'DISCUSSING'].includes(request.status)
            || (request.kind === 'CORRECTION' && (request.status === 'AWAITING_CHECK' || workingCorrection(request))
              && request.baseRevisionId !== agreement.revisionId))"
            type="button" class="danger-outline" @click="cancel(request)">변경 요청 취소</button>
        </template>
        <WorkRequestWorkflow v-if="!requestEdit && !request.originInspectionId"
          :key="request.workRequestId + ':' + request.rowVersion" :request="request" :client="client"
          :writable="workflowWritable" @updated="emit('requestUpdated', request.workRequestId); act(load)" @busy="workflowBusy = $event" />
        <template v-if="canDraft">
          <p v-if="!editing && !counterSource" class="muted">금액이나 일정, 작업 범위를 바꾸려면 개정안을 작성하세요. 상대방이 동의하면 새 계약이 적용돼요.</p>
          <button v-if="!editing" type="button" @click="editing = true; consent = false">{{ counterSource ? '수정안 작성' : '개정안 작성' }}</button>
          <RevisionDraftForm v-else :agreement="agreement" :counter-seed="counterSeed" :counter-proposal-id="counterSource?.proposalId"
            @save="create(request, $event)" @cancel="reset" />
        </template>
        <article v-if="current && current.contract.terms.change && !editing" class="fields">
          <p v-if="current.contract.terms.change.counterProposalId" class="muted">개정안 #{{ current.contract.terms.change.counterProposalId }}에 대한 수정안</p>
          <RevisionComparison :key="current.proposalId + ':' + current.snapshotHash" :revision="current" :agreement="agreement" />
          <ContractPreview :proposal="current" />
          <template v-if="active && current.basisCurrent && current.contract.terms.change.baseSnapshotHash === agreement.snapshotHash">
            <form v-if="current.proposerId === actorId && current.status === 'DRAFT' && !pending" class="fields" @submit.prevent="respond(current,'submit')">
              <label>응답 기한 (현지 시각)<input v-model="expiry" type="datetime-local" required></label>
              <label><input v-model="consent" type="checkbox"> 개정안 전체를 확인하고 이 버전으로 제출합니다.</label>
              <button :disabled="!consent">개정안 제출</button>
            </form>
            <template v-if="current.responderId === actorId && current.canAccept">
              <label><input v-model="consent" type="checkbox"> 변경 조건과 개정안 전체를 확인하고 이 버전에 동의합니다.</label>
              <button :disabled="!consent" @click="respond(current,'accept')">동의하고 개정 계약 확정</button>
              <button @click="respond(current,'reject')">개정안 거절</button>
            </template>
            <button v-if="current.proposerId === actorId && current.status === 'PENDING'" @click="respond(current,'withdraw')">개정안 철회</button>
          </template>
        </article>
        <details v-for="prior in versions.slice(1)" :key="prior.proposalId">
          <summary>이전 개정안 #{{ prior.proposalId }} {{ labels[prior.status] ?? '상태 확인 필요' }}</summary>
          <ContractPreview :proposal="prior" />
        </details>
      </template>
    </fieldset>
  </section>
</template>

<style scoped>
.request-list button { width: 100%; display: grid; gap: .3rem; text-align: left; height: auto; margin-top: .5rem; }
.request-list button[aria-pressed=true] { border-color: var(--primary); }
.request-list span { white-space: pre-wrap; overflow-wrap: anywhere; }
.request-overview { min-width: 0; padding: .85rem; border-radius: .6rem; background: var(--soft); }
.request-overview p { margin: .4rem 0 0; white-space: pre-wrap; overflow-wrap: anywhere; }
fieldset { min-width: 0; padding: 0; border: 0; }
select, input:not([type=checkbox]), textarea { width: 100%; min-width: 0; padding: .6rem; font: inherit; }
label { display: grid; gap: .4rem; }
label:has(input[type=checkbox]) { display: flex; align-items: center; }
</style>

<script setup lang="ts">
import { computed, nextTick, onMounted, ref } from 'vue'
import { ApiError, api, currentAgreement, editWorkRequest, post } from './change-api'
import type { Agreement, ChangeRequest } from './change-api'
import { decideProposal, submitProposal } from './intake-api'
import type { Proposal } from './intake-api'
import { allPages } from './recruitment'
import { labels, won } from './contract-format'
import ContractPreview from './ContractPreview.vue'

const props = defineProps<{
  workspace: string; client: boolean; agreement: Agreement; archived: boolean
  initialRequest?: string; initialProposal?: string
}>()
const emit = defineEmits<{ refresh: []; analyze: [request: ChangeRequest] }>()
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
const error = ref('')
const consent = ref(false)
const expiry = ref('')
const editing = ref(false)
const requestEdit = ref<{ description: string; desiredBy: string } | null>(null)
const blank = () => ({
  requestKind: 'CHANGE', classificationReason: '', amountDeltaWon: 0, durationDeltaDays: 0,
  requirementId: '', title: '', text: '', kind: 'FUNCTION', scopeType: 'INCLUDED',
  method: '', expectedResult: '', environmentNote: '',
})
const form = ref(blank())
const active = computed(() => !props.archived && request.value?.basisCurrent &&
  request.value.baseRevisionId === props.agreement.revisionId)
const canEditRequest = computed(() => props.client && active.value && !pending.value
  && request.value?.kind === 'UNKNOWN' && ['WAITING', 'DISCUSSING'].includes(request.value.status))
const status: Record<string,string> = {
  WAITING: '요청 등록', DISCUSSING: '협의 중', IN_PROGRESS: '계약 반영', CANCELED: '요청 취소',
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
  form.value = blank()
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
  history.value = proposals.filter(p => p.contract.terms.change && (!props.client || p.status !== 'DRAFT'))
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
function chooseItem() {
  const item = props.agreement.contract.items.find(i => i.requirementId === form.value.requirementId)
  form.value.title = item?.name ?? ''
  form.value.text = item?.description ?? ''
  form.value.method = form.value.expectedResult = form.value.environmentNote = ''
}
function create(r: ChangeRequest) {
  if (!active.value || props.client || pending.value) return
  const f = form.value
  const body = {
    expectedRequestVersion: r.rowVersion, expectedEpoch: r.stateEpoch, baseRevisionId: r.baseRevisionId,
    requestKind: f.requestKind, classificationReason: f.classificationReason,
    amountDeltaWon: f.requestKind === 'CORRECTION' ? 0 : f.amountDeltaWon, durationDeltaDays: f.durationDeltaDays,
    patches: [{ requirementId: f.requirementId || null, title: f.title, text: f.text, kind: f.kind,
      scopeType: f.scopeType, criteria: f.scopeType === 'EXCLUDED' ? [] : [{
        inspectorType: 'CLIENT', method: f.method, expectedResult: f.expectedResult, environmentNote: f.environmentNote,
      }] }],
  }
  return act(async () => {
    await post('/work-requests/' + r.workRequestId + '/change-drafts', body, key(r.workRequestId,body))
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
    await editWorkRequest(r, description, desiredBy, key('edit', r.workRequestId, r.rowVersion, description, desiredBy))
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
    <fieldset :disabled="busy" class="fields">
      <button type="button" @click="act(load)">최신 변경 상태 확인</button>
      <p v-if="!requests.length && !busy">등록된 변경 요청이 없어요.</p>
      <label v-if="requests.length">변경 요청 선택
        <select v-model="selected" @change="chooseRequest">
          <option v-for="r in requests" :key="r.workRequestId" :value="r.workRequestId">
            {{ status[r.status] ?? r.status }} · {{ r.description.slice(0,50) }}
          </option>
        </select>
      </label>
      <article v-if="historical" class="fields">
        <ContractPreview :proposal="historical" />
        <button type="button" @click="openedProposal = ''">최근 개정안 보기</button>
      </article>
      <template v-else-if="request">
        <form v-if="requestEdit" class="fields" @submit.prevent="saveRequest(request)">
          <label>요청 내용<textarea v-model="requestEdit.description" rows="4" maxlength="4000" required /></label>
          <label>희망 처리일<input v-model="requestEdit.desiredBy" type="date"></label>
          <div class="actions">
            <button class="primary" type="submit" :disabled="!requestEdit.description.trim()">수정 저장</button>
            <button type="button" @click="requestEdit = null">닫기</button>
          </div>
        </form>
        <template v-else>
          <p class="preserve">{{ request.description }}</p>
          <p v-if="request.desiredBy" class="muted">희망 처리일 {{ request.desiredBy }}</p>
          <p v-if="!active" class="muted">이 요청은 현재 계약에서 추가 협의할 수 없어요.</p>
          <div v-else-if="canEditRequest" class="actions">
            <button type="button" @click="requestEdit = { description: request.description, desiredBy: request.desiredBy ?? '' }">요청 수정</button>
            <button type="button" @click="emit('analyze',request)">AI 비교 보기</button>
            <button type="button" class="danger-outline" @click="cancel(request)">변경 요청 취소</button>
          </div>
        </template>
        <template v-if="active && !client && !pending">
          <button v-if="!editing" type="button" @click="editing = true; consent = false">개정안 작성</button>
          <form v-else class="fields" @submit.prevent="create(request)">
            <label>변경 유형<select v-model="form.requestKind">
              <option value="CHANGE">계약 범위 변경</option><option value="CORRECTION">기존 범위 오류 수정 (무상)</option>
            </select></label>
            <label>판단 사유<textarea v-model.trim="form.classificationReason" required maxlength="2000"></textarea></label>
            <label v-if="form.requestKind === 'CHANGE'">금액 증감 (원, 감액은 음수)<input v-model.number="form.amountDeltaWon" type="number" required></label>
            <label>기간 증감 (일, 단축은 음수)<input v-model.number="form.durationDeltaDays" type="number" required></label>
            <label>변경 대상<select v-model="form.requirementId" :required="form.requestKind === 'CORRECTION'" @change="chooseItem">
              <option value="">{{ form.requestKind === 'CHANGE' ? '새 항목 추가' : '기존 항목 선택' }}</option>
              <option v-for="i in agreement.contract.items" :key="i.requirementId" :value="i.requirementId">{{ i.name }}</option>
            </select></label>
            <label>항목명<input v-model.trim="form.title" required maxlength="160"></label>
            <label>구분<select v-model="form.kind"><option value="FUNCTION">기능</option><option value="QUALITY">품질</option><option value="DELIVERABLE">납품물</option></select></label>
            <label>범위<select v-model="form.scopeType"><option value="INCLUDED">포함</option><option value="EXCLUDED">제외</option></select></label>
            <label>변경 후 내용<textarea v-model.trim="form.text" required maxlength="2000"></textarea></label>
            <p v-if="form.requirementId">선택한 항목의 기존 검수 기준을 교체합니다.</p>
            <template v-if="form.scopeType === 'INCLUDED'">
              <label>의뢰인 확인 방법<textarea v-model.trim="form.method" required maxlength="2000"></textarea></label>
              <label>예상 결과<textarea v-model.trim="form.expectedResult" required maxlength="2000"></textarea></label>
              <label>검수 환경<textarea v-model.trim="form.environmentNote" required maxlength="2000"></textarea></label>
            </template>
            <button>개정안 저장하고 전체 확인</button>
            <button type="button" @click="reset">작성 취소</button>
          </form>
        </template>
        <article v-if="current && current.contract.terms.change && !editing" class="fields">
          <h3>{{ current.contract.terms.change.requestKind === 'CORRECTION' ? '오류 수정' : '계약 범위 변경' }}</h3>
          <p>{{ current.contract.terms.change.classificationReason }}</p>
          <p>금액 {{ won(current.contract.terms.change.baseAmountWon) }} → {{ won(current.contract.amountWon) }}</p>
          <p>기간 {{ current.contract.terms.change.baseDurationDays }}일 → {{ current.contract.durationDays }}일</p>
          <ContractPreview :proposal="current" />
          <template v-if="active && current.basisCurrent && current.contract.terms.change.baseSnapshotHash === agreement.snapshotHash">
            <form v-if="!client && current.status === 'DRAFT' && !pending" class="fields" @submit.prevent="respond(current,'submit')">
              <label>응답 기한 (현지 시각)<input v-model="expiry" type="datetime-local" required></label>
              <label><input v-model="consent" type="checkbox"> 개정안 전체를 확인하고 이 버전으로 제출합니다.</label>
              <button :disabled="!consent">개정안 제출</button>
            </form>
            <template v-if="client && current.canAccept">
              <label><input v-model="consent" type="checkbox"> 변경 조건과 개정안 전체를 확인하고 이 버전에 동의합니다.</label>
              <button :disabled="!consent" @click="respond(current,'accept')">동의하고 개정 계약 확정</button>
              <button @click="respond(current,'reject')">개정안 거절</button>
            </template>
            <button v-if="!client && current.status === 'PENDING'" @click="respond(current,'withdraw')">개정안 철회</button>
          </template>
        </article>
        <details v-for="prior in versions.slice(1)" :key="prior.proposalId">
          <summary>이전 개정안 #{{ prior.proposalId }} {{ labels[prior.status] ?? prior.status }}</summary>
          <ContractPreview :proposal="prior" />
        </details>
      </template>
    </fieldset>
  </section>
</template>

<style scoped>
fieldset { min-width: 0; padding: 0; border: 0; }
select, input:not([type=checkbox]), textarea { width: 100%; min-width: 0; padding: .6rem; font: inherit; }
label { display: grid; gap: .4rem; }
label:has(input[type=checkbox]) { display: flex; align-items: center; }
</style>

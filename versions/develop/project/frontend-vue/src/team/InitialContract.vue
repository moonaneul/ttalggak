<script setup lang="ts">
import DocumentPanel from './DocumentPanel.vue'
import InvitationRequirements from './InvitationRequirements.vue'
import { computed, nextTick, onMounted, ref } from 'vue'
import NegotiationClose from './NegotiationClose.vue'
import ContractPreview from './ContractPreview.vue'
import { labels, termInputs, won, environmentNote } from './contract-format'
import { useRoute } from 'vue-router'
import { api, ApiError, currentMember, currentProject } from './change-api'
import {
  copyInitialDraft, decideProposal, getInvitation, getProposal, latestInitial, prepareProposal, proposals,
  saveDirectDraft, submitProposal, supplementDraft,
} from './intake-api'
import type { InitialDraft, Invitation, Proposal, Scope } from './intake-api'

import { applyReplies, getApplication, latestOffer, startContract, threads } from './recruitment'
import type { Application, Offer, Posting, Thread } from './recruitment'
import { planInitialSelection } from './initial-contract-selection'

const route = useRoute()
const selected = route.name === 'selected-contract'
const proposalQuery = route.query.proposal
const requestedProposalId = typeof proposalQuery === 'string' && /^[1-9][0-9]{0,18}$/.test(proposalQuery) ? proposalQuery : undefined
const workspaceQuery = route.query.workspace
const requestedWorkspaceId = typeof workspaceQuery === 'string' && /^[1-9][0-9]{0,18}$/.test(workspaceQuery) ? workspaceQuery : undefined
const application = ref<Application>()
const originalPosting = ref<Posting>()
const offer = ref<Offer | null>()
const replies = ref<Thread[]>([])
const choices = ref<Record<string,string>>({})
const invitation = ref<Invitation | null>(null)
const draft = ref<InitialDraft | null>(null)
const proposal = ref<Proposal | null>(null)
const historicalProposal = ref<Proposal | null>(null)
const epoch = ref(0)
const memberId = ref('')
const phase = ref('')
const busy = ref(false)
const stale = ref(false)
const error = ref('')
const message = ref('')
const accept = ref(false)
const submit = ref(false)
const expiry = ref('')
const preparedId = ref<string | null>(null)
const scopeEdited = ref(false)
const termsEdited = ref(false)
const savedTermsNeedPreview = ref(false)
const amount = ref<number | null>(null)
const duration = ref<number | null>(null)
const scope = ref<{ draftItemId: string; title: string; text: string; excluded: boolean; scopeType: Scope }[]>([])
const criteria = ref<{ requirementId: string; inspectorType: string; method: string; expectedResult: string; environmentNote: string }[]>([])
const blankTerms = () => ({
  taxType: '', startMode: '', startDate: '', reviewDays: null as number | null, recheckDays: null as number | null,
  reviewStartRule: '', explicitReviewDate: '', paymentDueDate: '', paymentClause: '', additionalCosts: '',
  sourceCodeClause: '', defectSupportClause: '', cancellationClause: '',
})
const terms = ref(blankTerms())
const sender = computed(() => selected
  ? !!application.value && application.value.applicantId !== memberId.value
  : invitation.value?.senderId === memberId.value)
const workspace = computed(() => offer.value?.workspaceId ?? invitation.value?.workspaceId ?? '')
const mayEdit = computed(() => sender.value && phase.value === 'NEGOTIATING' && !stale.value
  && (!draft.value || (draft.value.status === 'DRAFT' && draft.value.basisCurrent)) && !proposal.value)
// Java can replace the selected replies on the same draft after a new answer changes
// the application row version. Only permit that recovery on the original revision pair.
const canReapplySelection = computed(() => selected && sender.value && phase.value === 'NEGOTIATING'
  && !stale.value && offer.value?.basisCurrent && !!application.value
  && (!draft.value || (draft.value.status === 'DRAFT'
    && draft.value.applicationRevisionId === application.value.applicationRevisionId
    && draft.value.postingRevisionId === application.value.postingRevisionId)))
const canEditSelection = computed(() => canReapplySelection.value && !proposal.value)
const selectionPlan = computed(() => application.value && draft.value
  ? planInitialSelection(application.value, draft.value, replies.value, choices.value, originalPosting.value) : null)
const requiresReapply = computed(() => !!draft.value && !draft.value.basisCurrent && canEditSelection.value)
const appliedItems = computed(() => draft.value?.items.filter(item => item.replyId) ?? [])
function markSelectionChanged() { scopeEdited.value = selectionPlan.value?.changed ?? false }
async function focusSection(id: string) {
  await nextTick()
  const section = document.getElementById(id)
  section?.focus({ preventScroll: true })
  section?.scrollIntoView({ block: 'center' })
}
const mayCopy = computed(() => sender.value && !stale.value && phase.value === 'NEGOTIATING' &&
  draft.value?.status === 'FROZEN' && !!proposal.value && ['REJECTED', 'WITHDRAWN', 'STALE'].includes(proposal.value.status))
const keyValue = ref<{ value: string; key: string } | null>(null)
function key(action: string, input: unknown) {
  const value = JSON.stringify([action, input])
  if (keyValue.value?.value !== value) keyValue.value = { value, key: crypto.randomUUID() }
  return keyValue.value.key
}
function restoreScope() {
  const current = draft.value
  choices.value = Object.fromEntries((current?.items ?? []).map(item => [item.requirementId, item.replyId ?? '']))
  scopeEdited.value = termsEdited.value = false
  savedTermsNeedPreview.value = !!current?.terms.supplement
  terms.value = blankTerms()
  amount.value = current?.totalAmountWon ?? null
  duration.value = current?.durationDays ?? null
  scope.value = (invitation.value?.draftSnapshot.items ?? []).map(item => {
    const saved = current?.items.find(value => value.draftItemId === item.itemId)
    return {
      title: item.title, draftItemId: item.itemId!, text: saved?.text ?? item.text,
      excluded: item.state === 'EXCLUDED',
      scopeType: saved?.scopeType ?? (item.state === 'EXCLUDED' ? 'EXCLUDED' : item.state === 'KNOWN' ? 'INCLUDED' : 'DEFERRED'),
    }
  })
  criteria.value = (current?.items ?? []).filter(item => item.scopeType === 'INCLUDED').map(item => ({
    requirementId: item.requirementId, inspectorType: 'CLIENT', method: '', expectedResult: '', environmentNote: '',
  }))
}
function verifyWorkspace(actual: string | null | undefined) {
  if (workspaceQuery !== undefined && (!requestedWorkspaceId || actual !== requestedWorkspaceId)) {
    throw new ApiError(404, 'RESOURCE_NOT_FOUND')
  }
}

async function load() {
  memberId.value = (await currentMember()).memberId
  const id = String(route.params.id)
  if (selected) {
    const [app, latest] = await Promise.all([getApplication(id), latestOffer(id)])
    verifyWorkspace(latest?.workspaceId)
    if (!latest?.workspaceId || latest.status !== 'ACCEPTED') throw new ApiError(409, 'STATE_CONFLICT')
    const [list, posting] = await Promise.all([threads(id), api<Posting>('/postings/' + app.postingId).catch(() => undefined)])
    originalPosting.value = posting?.postingRevisionId === app.postingRevisionId ? posting : undefined
    application.value = app
    offer.value = latest
    replies.value = list.filter(t => t.basisCurrent && t.status === 'ANSWERED' && t.latestReply)
  } else {
    const currentInvitation = await getInvitation(id)
    verifyWorkspace(currentInvitation.workspaceId)
    invitation.value = currentInvitation
  }
  if (!workspace.value) return
  const [project, latest, results] = await Promise.all([currentProject(workspace.value), latestInitial(workspace.value), proposals(workspace.value)])
  if (latest && latest.stateEpoch !== project.stateEpoch) throw new ApiError(409, 'STALE_REVISION')
  let page = results
  const matches = (item: Proposal) => latest ? item.revisionId === latest.revisionId :
    item.status === 'APPROVED' && !item.contract.terms.change &&
      (selected ? item.contract.terms.applicationRevisionId === application.value?.applicationRevisionId
        : item.contract.terms.invitationId === invitation.value?.invitationId)
  while (page.nextCursor && !page.items.some(matches)) page = await proposals(workspace.value, page.nextCursor)
  const currentProposal = page.items.find(matches) ?? null
  const historical = requestedProposalId && requestedProposalId !== currentProposal?.proposalId
    ? await getProposal(requestedProposalId)
    : null
  if (historical && (historical.workspaceId !== workspace.value || historical.status === 'DRAFT')) {
    throw new ApiError(404, 'RESOURCE_NOT_FOUND')
  }
  phase.value = project.phase
  epoch.value = project.stateEpoch
  draft.value = latest
  proposal.value = currentProposal
  historicalProposal.value = historical
  preparedId.value = null
  accept.value = submit.value = false
  restoreScope()
  stale.value = false
}
async function run(work: () => Promise<void>, success?: string) {
  if (busy.value) return
  busy.value = true
  message.value = error.value = ''
  try { await work(); if (success) message.value = success }
  catch (cause) {
    const code = cause instanceof ApiError ? cause.code : ''
    stale.value ||= ['STALE_REVISION', 'STATE_CONFLICT', 'IDEMPOTENCY_EXPIRED', 'RESOURCE_NOT_FOUND'].includes(code)
    error.value = ({
      STALE_REVISION: '계약 기준이 바뀌었어요. 최신 계약안을 다시 열어 확인해 주세요.',
      RESOURCE_NOT_FOUND: '이 링크의 계약 협의를 열 수 없어요. 내 작업에서 확인해 주세요.',
      STATE_CONFLICT: '현재 상태에서 처리할 수 없어요. 최신 계약안을 다시 확인해 주세요.',
      VALIDATION_FAILED: '금액, 기간, 포함 항목과 항목별 검수 기준을 확인해 주세요.',
    } as Record<string,string>)[code] ?? '요청을 처리하지 못했어요. 최신 상태를 확인하거나 다시 시도해 주세요.'
  } finally { busy.value = false }
}
onMounted(() => run(load))

function saveScope() {
  if (!mayEdit.value || !amount.value || !duration.value) return
  const items = scope.value.map(({ draftItemId, text, scopeType }) => ({ draftItemId, text: text.trim(), scopeType }))
  if (items.some(item => !item.text)) { error.value = '각 항목에 합의할 범위나 제외 사유를 작성해 주세요.'; return }
  const input = { expectedEpoch: epoch.value, expectedDraftVersion: draft.value?.rowVersion ?? 0, amountWon: amount.value, durationDays: duration.value, items }
  return run(async () => {
    draft.value = await saveDirectDraft(workspace.value, input, key('scope', input))
    epoch.value = draft.value.stateEpoch
    restoreScope()
  }, '금액과 작업 범위를 저장했어요.')
}
function saveSelection(app: Application) {
  if (!canEditSelection.value) return
  const plan = selectionPlan.value
  if (draft.value && !plan?.valid) { error.value = '최신 답변을 선택하고 금액과 기간을 확인해 주세요.'; return }
  return run(async () => {
    const current = draft.value
    if (!current) {
      draft.value = await startContract(workspace.value, app, epoch.value, key('create', [app.applicationId, epoch.value]))
    } else {
      const selections = plan!.selections
      draft.value = await applyReplies(workspace.value, app, current, selections, key('replies', [current.stateEpoch, selections]))
    }
    epoch.value = draft.value.stateEpoch
    restoreScope()
  }, '계약 범위와 합계 금액을 확인해 주세요.')
}
function saveTerms() {
  const current = draft.value
  if (!mayEdit.value || !current || scopeEdited.value) return
  const input = {
    ...terms.value, startDate: terms.value.startMode === 'FIXED_DATE' ? terms.value.startDate : null,
    explicitReviewDate: terms.value.reviewStartRule === 'EXPLICIT_DATE' ? terms.value.explicitReviewDate : null,
    paymentDueDate: terms.value.paymentDueDate || null, criteria: criteria.value,
  }
  return run(async () => {
    draft.value = await supplementDraft(workspace.value, current, input, key('terms', [current.stateEpoch, input]))
    epoch.value = draft.value.stateEpoch
    termsEdited.value = false
    savedTermsNeedPreview.value = false
  }, '검수와 지급 조건을 저장했어요.')
}
function editPrepared() {
  if (!sender.value || proposal.value?.status !== 'DRAFT') return
  const snapshot = proposal.value.contract
  const schedule = snapshot.scheduleAndReview
  terms.value.taxType = String(schedule.taxType ?? '')
  terms.value.startMode = String(schedule.startMode ?? '')
  terms.value.startDate = String(schedule.startDate ?? '')
  terms.value.reviewStartRule = String(schedule.reviewStartRule ?? '')
  terms.value.explicitReviewDate = String(schedule.explicitReviewDate ?? '')
  terms.value.reviewDays = Number(schedule.reviewDays) || null
  terms.value.recheckDays = Number(schedule.recheckDays) || null
  terms.value.paymentDueDate = snapshot.payments[0]?.dueDate ?? ''
  for (const { key } of termInputs) terms.value[key] = snapshot.terms.supplement?.[key] ?? ''
  criteria.value = snapshot.criteria.map(item => ({
    requirementId: String(item.requirementId), inspectorType: item.inspectorType, method: item.method,
    expectedResult: item.expectedResult, environmentNote: environmentNote(item.environmentJson),
  }))
  savedTermsNeedPreview.value = false
  termsEdited.value = false
  preparedId.value = proposal.value.proposalId
  proposal.value = null
  submit.value = false
  expiry.value = ''
}

function prepare() {
  const current = draft.value
  if (!mayEdit.value || !current?.terms.supplement || scopeEdited.value || termsEdited.value) return
  return run(async () => {
    const preview = preparedId.value ? await getProposal(preparedId.value)
      : await prepareProposal(workspace.value, current, key('prepare', current.snapshotHash))
    if (preview.snapshotHash !== current.snapshotHash || preview.stateEpoch !== current.stateEpoch) {
      throw new ApiError(409, 'STALE_REVISION')
    }
    proposal.value = preview
  }, '제출할 계약안을 만들었어요. 전체 내용을 확인해 주세요.')
}
function send() {
  const current = proposal.value
  if (!current || !sender.value || !submit.value || !expiry.value || stale.value) return
  const expiresAt = new Date(expiry.value).toISOString()
  if (Date.parse(expiresAt) <= Date.now()) { error.value = '미래의 응답 기한을 지정해 주세요.'; return }
  return run(async () => {
    proposal.value = await submitProposal(current, expiresAt, key('submit', [current.stateEpoch, current.snapshotHash, expiresAt]))
    submit.value = false
  }, '동일한 계약안에 대한 확인을 기록하고 상대에게 제출했어요.')
}
function decide(action: 'accept' | 'reject' | 'withdraw') {
  const current = proposal.value
  if (!current || stale.value || (action === 'accept' && (!accept.value || !current.canAccept))) return
  return run(async () => {
    proposal.value = await decideProposal(current, action, key(action, [current.stateEpoch, current.snapshotHash]))
    phase.value = action === 'accept' ? 'DEVELOPING' : phase.value
    await load()
  }, action === 'accept' ? '양측이 같은 계약안에 동의했어요.' : '계약안에 응답을 기록했어요.')
}
function copy() {
  const current = draft.value
  if (!current || !mayCopy.value) return
  return run(async () => {
    await copyInitialDraft(workspace.value, current, key('copy', current.stateEpoch))
    await load()
  }, '기존 이력과 별도로 편집할 새 초안을 만들었어요.')
}
</script>

<template>
  <main class="account-page initial-page">
    <RouterLink v-if="selected && application && sender" :to="{ name: 'posting-applicants', params: { id: application.postingId }, query: { application: application.applicationId } }" class="text-link">지원자 확인</RouterLink>
    <RouterLink v-else-if="selected" :to="{ name: 'applications' }" class="text-link">내 지원</RouterLink>
    <RouterLink v-else :to="{ name: 'intake', query: { box: sender ? 'sent' : 'received' } }" class="text-link">{{ sender ? '보낸 초대' : '받은 초대' }}</RouterLink>
    <h1>최초 계약 협의</h1>
    <p v-if="workspace && (application || invitation)"><span class="badge">내 역할 · {{ sender ? '의뢰인' : '개발자' }}</span></p>
    <p v-if="message" role="status">{{ message }}</p>
    <p v-if="error" role="alert" class="account-error">{{ error }}</p>
    <section v-if="historicalProposal" class="account-panel">
      <p>이전 계약안이에요. 최신 계약안을 열어 현재 응답 상태를 확인해 주세요.</p>
      <ContractPreview :proposal="historicalProposal" />
      <RouterLink :to="{ name: selected ? 'selected-contract' : 'initial-contract', params: route.params, query: { workspace: requestedWorkspaceId } }">현재 계약 협의 보기</RouterLink>
    </section>
    <template v-else>
    <button class="button" type="button" :disabled="busy" @click="run(load)">최신 계약 상태 확인</button>
    <DocumentPanel v-if="workspace && phase" :key="workspace" scope="workspace" :target-id="workspace"
      :upload-disabled="['NEGOTIATION_CLOSED', 'CLOSED_EARLY', 'CLOSED_NORMAL'].includes(phase)" />
    <NegotiationClose v-if="phase === 'NEGOTIATING'" :workspace="workspace" :epoch="epoch"
      :direct="!selected" :disabled="busy || stale" @closed="phase = $event.phase; message = ''; error = ''" />
    <p v-if="phase === 'NEGOTIATION_CLOSED'" role="status">종료된 협의입니다. 이 계약안을 더 이상 수정하거나 수락할 수 없어요.</p>
    <template v-else>
    <p v-if="invitation && !workspace">개발자가 초대를 수락하면 계약 협의를 열 수 있어요.</p>
    <section v-if="workspace && invitation" class="account-panel">
      <h2>{{ invitation.draftSnapshot.title }}</h2>
      <p class="muted">초대자 {{ invitation.senderNickname ?? '#' + invitation.senderId }} ({{ invitation.senderSide === 'DEVELOPER' ? '개발자' : '의뢰인' }})</p>
      <template v-if="(sender || invitation.status === 'ACCEPTED') && invitation.draftSnapshot.items">
        <p>{{ invitation.draftSnapshot.brief }}</p>
        <InvitationRequirements :items="invitation.draftSnapshot.items" open />
      </template>
      <RouterLink v-if="proposal?.status === 'APPROVED'" :to="{ name:'projects', query:{ workspace } }">확정 계약과 납품 화면 열기</RouterLink>
      <p v-else-if="!sender && !proposal">의뢰인이 계약안을 제출하면 전체 조건을 확인할 수 있어요.</p>
    </section>
    <section v-if="application && workspace" class="account-panel">
      <h2>선정한 지원서 #{{ application.applicationId }}</h2>
      <p>최초 견적 {{ won(application.quoteAmountWon) }} / {{ application.durationDays }}일</p>
      <p>{{ application.workPlan }} / 추가 비용 조건 — {{ application.additionalCosts }}</p>
      <RouterLink v-if="proposal?.status === 'APPROVED'" :to="{ name:'projects', query:{ workspace } }">확정 계약과 납품 화면 열기</RouterLink>
      <p v-else-if="!sender && !proposal">의뢰인이 계약안을 제출하면 전체 조건을 확인할 수 있어요.</p>
      <form v-if="canEditSelection" class="fields" @submit.prevent="saveSelection(application)">
        <template v-if="draft && selectionPlan">
          <h3>계약 조건 반영</h3>
          <p v-if="requiresReapply" class="message" role="status">지원자가 답변을 추가하거나 수정했어요. 최신 답변 기준으로 범위를 다시 저장해 주세요.</p>
          <dl class="facts selection-totals">
            <div><dt>저장된 계약 금액</dt><dd>{{ won(draft.totalAmountWon) }}</dd></div>
            <div><dt>반영 후 예상 금액</dt><dd>{{ selectionPlan.valid && selectionPlan.amountWon !== null ? won(selectionPlan.amountWon) : '다시 확인 필요' }}</dd></div>
            <div><dt>저장된 작업 기간</dt><dd>{{ draft.durationDays }}일</dd></div>
            <div><dt>반영 후 예상 기간</dt><dd>{{ selectionPlan.valid && selectionPlan.durationDays !== null ? selectionPlan.durationDays + '일' : '다시 확인 필요' }}</dd></div>
          </dl>
          <p class="muted">최초 견적에 선택한 답변의 추가 비용·기간만 합산합니다. 저장 후 서버에서 다시 확인합니다.</p>
          <div v-if="appliedItems.length" class="applied-links">
            <strong>반영된 항목 {{ appliedItems.length }}개</strong>
            <div class="actions">
              <button v-for="item in appliedItems" :key="item.requirementId" type="button" class="button" @click="focusSection('contract-item-' + item.requirementId)">{{ item.title }} 확인</button>
            </div>
          </div>
          <fieldset v-for="row in selectionPlan.rows" :id="'contract-item-' + row.item.requirementId" :key="row.item.requirementId"
            class="fields selection-item" :class="{ 'selection-applied': row.item.replyId, 'selection-changed': row.changed || row.invalid }" tabindex="-1">
            <legend>{{ row.item.title }}</legend>
            <div class="section-heading">
              <span class="badge" :data-state="row.item.scopeType === 'DEFERRED' ? 'PENDING' : undefined">{{ labels[row.item.scopeType] }}</span>
              <span v-if="row.item.replyId" class="badge" data-state="APPLIED">답변 반영됨</span>
            </div>
            <p class="preserve"><strong>저장된 조건</strong> {{ row.item.text }}</p>
            <p v-if="row.answer?.text" class="muted preserve">지원 당시 답변 · {{ row.answer.text }}</p>
            <label v-if="row.options.length || row.chosenId">
              반영할 답변
              <select v-model="choices[row.item.requirementId]" :disabled="busy" @change="markSelectionChanged">
                <option value="">원래 공고 조건 사용</option>
                <option v-if="row.invalid && row.chosenId" :value="row.chosenId" disabled>이전 답변 · 최신 답변 재선택 필요</option>
                <option v-for="thread in row.options" :key="thread.threadId" :value="thread.latestReply!.replyId"
                  :disabled="row.original?.state === 'EXCLUDED'">
                  {{ thread.latestReply!.proposedTerm }} (+{{ won(thread.latestReply!.additionalAmountWon) }}, +{{ thread.latestReply!.additionalDays }}일)
                </option>
              </select>
            </label>
            <p v-if="row.invalid" class="error" role="status">현재 반영할 수 없는 답변이에요. 최신 답변 또는 원래 공고 조건을 선택해 주세요.</p>
            <div v-else-if="row.chosen?.latestReply" class="selection-preview">
              <p class="muted preserve">질문 · {{ row.chosen.question }}</p>
              <p class="preserve">답변 · {{ row.chosen.latestReply.answer }}</p>
              <p class="preserve"><strong>반영할 조건</strong> {{ row.afterText }}</p>
              <p class="muted">추가 비용 {{ won(row.chosen.latestReply.additionalAmountWon) }} / 추가 기간 {{ row.chosen.latestReply.additionalDays }}일</p>
            </div>
            <div v-else-if="row.changed" class="selection-preview">
              <p class="preserve"><strong>반영 후</strong> {{ row.afterText ?? '원래 공고 조건으로 복원합니다. 저장 후 확인해 주세요.' }} <span v-if="row.afterScope" class="badge">{{ labels[row.afterScope] }}</span></p>
            </div>
            <button v-if="row.item.replyId && row.item.scopeType === 'INCLUDED' && mayEdit && !scopeEdited && !savedTermsNeedPreview && !draft.items.some(item => item.scopeType === 'DEFERRED')"
              class="text-link" type="button" @click="focusSection('contract-criterion-' + row.item.requirementId)">이 항목의 검수 기준 작성</button>
          </fieldset>
          <p v-if="selectionPlan.overLimit" class="error" role="alert">선택한 조건의 합계 또는 항목 수가 저장 한도를 넘었어요.</p>
          <p v-if="draft.items.some(i => i.scopeType === 'DEFERRED')">미정 항목은 지원자의 답변을 선택해 범위를 확정해 주세요.</p>
          <p v-if="scopeEdited || requiresReapply" class="muted">범위를 저장하면 검수와 지급 조건을 다시 작성해야 해요.</p>
          <RouterLink :to="{ name: 'posting-applicants', params: { id: application.postingId }, query: { application: application.applicationId } }" class="text-link">다시 질문하거나 답변 확인하기</RouterLink>
        </template>
        <button v-if="!draft || scopeEdited || requiresReapply" class="button primary" :disabled="busy || (!!draft && !selectionPlan?.valid)">{{ draft ? (requiresReapply ? '최신 답변 기준으로 다시 저장' : '선택한 답변 반영') : '지원서로 계약 초안 만들기' }}</button>
      </form>
    </section>
    <form v-if="mayEdit && workspace && !selected" class="account-panel" @input="scopeEdited = true" @submit.prevent="saveScope">
      <h2>계약 금액과 범위</h2>
      <label>계약 금액 (원)<input v-model.number="amount" type="number" required min="1" max="999999999999999"></label>
      <label>작업 기간 (일)<input v-model.number="duration" type="number" required min="1" max="36500"></label>
      <fieldset v-for="item in scope" :key="item.draftItemId" class="fields">
        <legend>{{ item.title }}</legend>
        <label>계약 범위 상태
          <select v-model="item.scopeType" :disabled="item.excluded">
            <option value="INCLUDED">포함</option><option value="EXCLUDED">제외</option><option value="DEFERRED">미정</option>
          </select>
        </label>
        <label>합의할 작업 범위<textarea v-model="item.text" rows="2" maxlength="2000" required></textarea></label>
      </fieldset>
      <button class="button primary" type="submit" :disabled="busy">금액과 범위 저장</button>
      <p v-if="draft?.terms.supplement">금액과 범위를 다시 저장하면 검수·지급 조건도 다시 확인해야 해요.</p>
    </form>
    <section v-if="mayEdit && draft?.terms.supplement && savedTermsNeedPreview" class="account-panel fields">
      <h2>저장된 검수와 지급 조건</h2>
      <p>저장한 전체 계약안에서 검수 일정, 기준 및 지급 조건을 확인하고 이어서 편집할 수 있어요.</p>
      <dl class="facts"><div v-for="{ key, label } in termInputs" :key="key"><dt>{{ label }}</dt><dd>{{ draft.terms.supplement[key] }}</dd></div></dl>
      <button type="button" class="button primary" :disabled="busy || scopeEdited" @click="prepare">저장된 전체 계약안 확인</button>
    </section>
    <form v-else-if="mayEdit && draft && criteria.length && !draft.items.some(item => item.scopeType === 'DEFERRED')" class="account-panel" @input="termsEdited = true" @submit.prevent="saveTerms">
      <h2>검수와 지급 조건</h2>
      <label>부가세 처리<select v-model="terms.taxType" required><option value="">선택</option><option value="INCLUDED">포함</option><option value="EXCLUDED">별도</option><option value="EXEMPT">면세</option></select></label>
      <label>착수 방식<select v-model="terms.startMode" required><option value="">선택</option><option value="AGREED_START">착수일 협의</option><option value="FIXED_DATE">착수일 지정</option></select></label>
      <label v-if="terms.startMode === 'FIXED_DATE'">착수일<input v-model="terms.startDate" type="date" required></label>
      <label>검수 시작 조건<select v-model="terms.reviewStartRule" required><option value="">선택</option><option value="SUBMISSION">납품 제출일</option><option value="ACCESS_CONFIRMED">접근 확인일</option><option value="EXPLICIT_DATE">시작일 지정</option></select></label>
      <label v-if="terms.reviewStartRule === 'EXPLICIT_DATE'">검수 시작일<input v-model="terms.explicitReviewDate" type="date" required></label>
      <label>검수 기간 (일)<input v-model.number="terms.reviewDays" type="number" min="1" max="3650" required></label>
      <label>재검수 기간 (일)<input v-model.number="terms.recheckDays" type="number" min="1" max="3650" required></label>
      <label>약정 지급일 (선택)<input v-model="terms.paymentDueDate" type="date"></label>
      <label v-for="{ key, label, hint } in termInputs" :key="key">{{ label }}
        <textarea v-model="terms[key]" :aria-describedby="'term-hint-' + key" maxlength="2000" rows="2" required></textarea>
        <small :id="'term-hint-' + key" class="muted">{{ hint }}</small>
      </label>
      <fieldset v-for="item in criteria" :key="item.requirementId" :id="'contract-criterion-' + item.requirementId" tabindex="-1" class="fields">
        <legend>검수 기준 · {{ draft.items.find(row => row.requirementId === item.requirementId)?.title }}</legend>
        <label>검수 주체<select v-model="item.inspectorType"><option value="CLIENT">의뢰인</option><option value="DEVELOPER">개발자</option><option value="EXTERNAL_REPORT">외부 보고서</option></select></label>
        <label>확인 방법<textarea v-model="item.method" rows="2" maxlength="2000" required></textarea></label>
        <label>예상 결과<textarea v-model="item.expectedResult" rows="2" maxlength="2000" required></textarea></label>
        <label>검수 환경<textarea v-model="item.environmentNote" rows="2" maxlength="2000" required></textarea></label>
      </fieldset>
      <button class="button primary" type="submit" :disabled="busy || scopeEdited">검수와 지급 조건 저장</button>
      <p v-if="scopeEdited">바꾼 금액과 작업 범위를 먼저 저장해 주세요.</p>
      <p v-else-if="draft.terms.supplement && !termsEdited">저장한 조건으로 전체 계약안을 미리 볼 수 있어요.</p>
      <button v-if="draft.terms.supplement" class="button" type="button" :disabled="busy || scopeEdited || termsEdited" @click="prepare">저장된 계약안 미리보기</button>
    </form>
    <p v-else-if="mayEdit && draft">미정 항목을 포함 또는 제외로 저장한 뒤 검수 기준을 작성해 주세요.</p>
    <section v-if="proposal" class="account-panel">
      <ContractPreview :proposal="proposal" />
      <form v-if="sender && proposal.basisCurrent && proposal.status === 'DRAFT' && !stale" class="fields" @submit.prevent="send">
        <button class="button" type="button" :disabled="busy" @click="editPrepared">계약안 다시 편집</button>
        <label>상대 응답 기한 (이 기기의 시간대)<input v-model="expiry" type="datetime-local" required></label>
        <label class="account-check"><input v-model="submit" type="checkbox"> 위 계약안 전체를 확인하고 이 버전으로 제출해요.</label>
        <button class="button primary" type="submit" :disabled="busy || !submit">계약안 제출</button>
      </form>
      <div v-if="sender && proposal.status === 'DRAFT' && !proposal.basisCurrent && canReapplySelection" class="fields">
        <p role="status">답변이 바뀌어 현재 미리보기의 기준이 오래됐어요. 최신 조건을 다시 반영해 주세요.</p>
        <button type="button" class="button primary" :disabled="busy" @click="editPrepared">최신 답변으로 다시 편집</button>
      </div>
      <template v-if="proposal.status === 'PENDING' && proposal.basisCurrent && !stale">
        <div v-if="proposal.canAccept" class="fields">
          <label class="account-check"><input v-model="accept" type="checkbox"> 위 계약안 전체를 확인했으며 이 버전에 동의해요.</label>
          <div class="actions">
            <button class="button primary" type="button" :disabled="busy || !accept" @click="decide('accept')">이 계약안에 동의</button>
            <button class="button" type="button" :disabled="busy" @click="decide('reject')">계약안 거절</button>
          </div>
        </div>
        <button v-else-if="sender" class="button" type="button" :disabled="busy" @click="decide('withdraw')">제출한 계약안 철회</button>
      </template>
      <button v-if="mayCopy" class="button" type="button" :disabled="busy" @click="copy">이 계약안에서 새 초안 작성</button>
    </section>
    </template>
    </template>
  </main>
</template>

<style scoped>
.initial-page { width: min(780px, calc(100% - 2rem)); overflow-wrap: anywhere; }
.initial-page > * { margin-bottom: .85rem; }
h2, h3, p, ul, dl { margin: 0; }
.fields, fieldset { display: grid; gap: .6rem; }
fieldset { min-width: 0; border: 1px solid var(--border); border-radius: .45rem; }
select, textarea { width: 100%; padding: .55rem; font: inherit; border: 1px solid var(--border); border-radius: .4rem; }
.actions { display: flex; flex-wrap: wrap; gap: .5rem; }
</style>

<style scoped>
.selection-totals { grid-template-columns: repeat(2, minmax(0, 1fr)); }
.selection-item { border: 1px solid var(--border); border-radius: 10px; padding: 14px; min-width: 0; scroll-margin-top: 20px; }
.selection-item legend { font-weight: 750; padding: 0 5px; overflow-wrap: anywhere; max-width: 100%; }
.selection-applied { border-left: 3px solid var(--green); }
.selection-changed { border-left: 3px solid var(--accent); }
.selection-preview { padding: 12px; background: var(--soft); border-radius: 8px; display: grid; gap: 8px; overflow-wrap: anywhere; }
.applied-links { display: grid; gap: 8px; }
.selection-item .text-link { justify-self: start; }
@media (max-width: 420px) { .selection-totals { gap: 8px; padding: 10px; } .selection-item { padding: 10px; } }
</style>

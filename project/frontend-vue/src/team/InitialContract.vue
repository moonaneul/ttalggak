<script setup lang="ts">
import DocumentPanel from './DocumentPanel.vue'
import InvitationRequirements from './InvitationRequirements.vue'
import { computed, onMounted, ref } from 'vue'
import NegotiationClose from './NegotiationClose.vue'
import ContractPreview from './ContractPreview.vue'
import { labels, termInputs, won, environmentNote } from './contract-format'
import { useRoute } from 'vue-router'
import { useAuthStore } from './auth-store'
import { ApiError, currentProject } from './change-api'
import {
  copyInitialDraft, decideProposal, getInvitation, getProposal, latestInitial, prepareProposal, proposals,
  saveDirectDraft, submitProposal, supplementDraft,
} from './intake-api'
import type { InitialDraft, Invitation, Proposal, Scope } from './intake-api'

import { applyReplies, getApplication, latestOffer, startContract, threads } from './recruitment'
import type { Application, Offer, Thread } from './recruitment'

const route = useRoute()
const auth = useAuthStore()
const selected = route.name === 'selected-contract'
const proposalQuery = route.query.proposal
const requestedProposalId = typeof proposalQuery === 'string' && /^[1-9][0-9]{0,18}$/.test(proposalQuery) ? proposalQuery : undefined
const workspaceQuery = route.query.workspace
const requestedWorkspaceId = typeof workspaceQuery === 'string' && /^[1-9][0-9]{0,18}$/.test(workspaceQuery) ? workspaceQuery : undefined
const application = ref<Application>()
const offer = ref<Offer | null>()
const replies = ref<Thread[]>([])
const choices = ref<Record<string,string>>({})
function selectedReply(item: InitialDraft['items'][number]) {
  const replyId = choices.value[item.requirementId]
  return replies.value.find(t => t.itemId === item.postingItemId && t.latestReply?.replyId === replyId)?.latestReply
}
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
function checkSelection() {
  scopeEdited.value = !!draft.value?.items.some(item =>
    choices.value[item.requirementId] !== (item.replyId ?? ''))
}
// The server replaces all selections. Using the saved total would charge retained replies twice.
const selectionPreview = computed(() => {
  if (!application.value || !draft.value) return null
  let amount = application.value.quoteAmountWon
  let days = application.value.durationDays
  for (const item of draft.value.items) {
    if (!choices.value[item.requirementId]) continue
    const reply = selectedReply(item)
    if (!reply) return null
    amount += reply.additionalAmountWon
    days += reply.additionalDays
  }
  if (!Number.isSafeInteger(amount) || !Number.isSafeInteger(days)
      || amount > 999_999_999_999_999 || days > 2_147_483_647) return null
  return { amount, days }
})
function goToField(id: string) {
  const field = document.getElementById(id)
  field?.focus({ preventScroll: true })
  field?.scrollIntoView({ block: 'center' })
}
const termsEdited = ref(false)
const amount = ref<number | null>(null)
const duration = ref<number | null>(null)
const scope = ref<{ draftItemId: string; title: string; text: string; excluded: boolean; scopeType: Scope }[]>([])
const criteria = ref<{ requirementId: string; inspectorType: string; method: string; expectedResult: string; environmentNote: string }[]>([])
const terms = ref({
  taxType: '', startMode: '', startDate: '', reviewDays: null as number | null, recheckDays: null as number | null,
  reviewStartRule: '', explicitReviewDate: '', paymentDueDate: '', paymentClause: '', additionalCosts: '',
  sourceCodeClause: '', defectSupportClause: '', cancellationClause: '',
})
const sender = computed(() => selected
  ? !!application.value && application.value.applicantId !== memberId.value
  : invitation.value?.senderId === memberId.value)
const workspace = computed(() => offer.value?.workspaceId ?? invitation.value?.workspaceId ?? '')
const mayEdit = computed(() => sender.value && phase.value === 'NEGOTIATING' && !stale.value
  && (!draft.value || (draft.value.status === 'DRAFT' && draft.value.basisCurrent)) && !proposal.value)
const mayRefreshReplies = computed(() => {
  const app = application.value
  const current = draft.value
  return selected && sender.value && phase.value === 'NEGOTIATING' && !stale.value && !proposal.value
    && app?.status === 'ACCEPTED' && current?.status === 'DRAFT' && !current.basisCurrent
    && current.applicationRevisionId === app.applicationRevisionId && current.postingRevisionId === app.postingRevisionId
    && current.items.some(item => item.replyId && !replies.value.some(thread =>
      thread.itemId === item.postingItemId && thread.latestReply?.replyId === item.replyId))
})
const mayCopy = computed(() => sender.value && !stale.value && phase.value === 'NEGOTIATING' &&
  draft.value?.status === 'FROZEN' && !!proposal.value && ['REJECTED', 'WITHDRAWN', 'STALE'].includes(proposal.value.status))
const stage = computed(() => {
  if (phase.value === 'NEGOTIATION_CLOSED') return '협의 종료'
  if (stale.value) return '최신 계약 확인 필요'
  if (proposal.value) {
    if (proposal.value.status === 'PENDING' && proposal.value.canAccept) return '계약안 확인 필요'
    return labels[proposal.value.status] ?? '상태 확인 필요'
  }
  if (!workspace.value || phase.value !== 'NEGOTIATING') return ''
  if (!sender.value) return '계약안 도착 대기'
  if (mayRefreshReplies.value) return '답변 다시 선택 필요'
  if (!draft.value || scopeEdited.value || draft.value.items.some(item => item.scopeType === 'DEFERRED')) return '계약 범위 협의'
  if (!draft.value.terms.supplement || termsEdited.value) return '검수와 지급 조건 작성'
  return '계약안 미리보기 가능'
})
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
  memberId.value = auth.member?.memberId ?? ''
  const id = String(route.params.id)
  if (selected) {
    const [app, latest] = await Promise.all([getApplication(id), latestOffer(id)])
    verifyWorkspace(latest?.workspaceId)
    if (!latest?.workspaceId || latest.status !== 'ACCEPTED') throw new ApiError(409, 'STATE_CONFLICT')
    const list = await threads(id)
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
  if (!mayEdit.value) return
  if (!Number.isSafeInteger(amount.value) || !amount.value || amount.value < 1 || amount.value > 999_999_999_999_999) {
    error.value = '계약 금액을 1원 이상 999,999,999,999,999원 이하의 정수로 입력해 주세요.'
    goToField('contract-amount')
    return
  }
  if (!Number.isSafeInteger(duration.value) || !duration.value || duration.value < 1 || duration.value > 36500) {
    error.value = '작업 기간을 1일 이상 36,500일 이하의 정수로 입력해 주세요.'
    goToField('contract-days')
    return
  }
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
  if ((!mayEdit.value && !mayRefreshReplies.value) || (draft.value && (!scopeEdited.value || !selectionPreview.value))) return
  return run(async () => {
    const current = draft.value
    if (!current) {
      draft.value = await startContract(workspace.value, app, epoch.value, key('create', [app.applicationId, epoch.value]))
    } else {
      const selections = current.items.flatMap(item => {
        const id = choices.value[item.requirementId]
        if (!id) return []
        const thread = replies.value.find(t => t.itemId === item.postingItemId && t.latestReply?.replyId === id)
        if (!thread?.latestReply) throw new ApiError(409, 'STALE_REVISION')
        return [{ replyId: id, expectedThreadVersion: thread.rowVersion,
          finalText: thread.latestReply.proposedTerm, scopeType: 'INCLUDED' as const }]
      })
      draft.value = await applyReplies(workspace.value, app, current, selections, key('replies', [current.stateEpoch, selections]))
    }
    epoch.value = draft.value.stateEpoch
    restoreScope()
  }, '계약 범위와 합계 금액을 확인해 주세요.')
}
function saveTerms() {
  const current = draft.value
  if (!mayEdit.value || !current || scopeEdited.value) return
  const missingTerm = termInputs.find(({ key }) => !terms.value[key].trim())
  if (missingTerm) {
    error.value = missingTerm.label + ' 항목을 작성해 주세요.'
    goToField('term-' + missingTerm.key)
    return
  }
  const missingCriterion = criteria.value.find(item =>
    !item.method.trim() || !item.expectedResult.trim() || !item.environmentNote.trim())
  if (missingCriterion) {
    const item = current.items.find(row => row.requirementId === missingCriterion.requirementId)
    error.value = (item?.title ?? '해당 작업') + ' 검수 기준에 확인 방법, 예상 결과와 검수 환경을 작성해 주세요.'
    goToField('criterion-' + missingCriterion.requirementId)
    return
  }
  const input = {
    ...terms.value, startDate: terms.value.startMode === 'FIXED_DATE' ? terms.value.startDate : null,
    explicitReviewDate: terms.value.reviewStartRule === 'EXPLICIT_DATE' ? terms.value.explicitReviewDate : null,
    paymentDueDate: terms.value.paymentDueDate || null, criteria: criteria.value,
  }
  return run(async () => {
    draft.value = await supplementDraft(workspace.value, current, input, key('terms', [current.stateEpoch, input]))
    epoch.value = draft.value.stateEpoch
    termsEdited.value = false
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
  <section class="initial-page" aria-labelledby="initial-title">
    <header class="page-head">
      <div>
        <RouterLink v-if="selected && application && sender" :to="{ name: 'posting-applicants', params: { id: application.postingId }, query: { application: application.applicationId } }" class="text-link">지원자 확인</RouterLink>
        <RouterLink v-else-if="selected" :to="{ name: 'applications' }" class="text-link">내 지원</RouterLink>
        <RouterLink v-else :to="{ name: 'intake', query: { box: sender ? 'sent' : 'received' } }" class="text-link">{{ sender ? '보낸 초대' : '받은 초대' }}</RouterLink>
        <div class="contract-heading">
          <h1 id="initial-title">최초 계약 협의</h1>
          <span v-if="stage" class="badge">{{ stage }}</span>
        </div>
        <p v-if="workspace && phase" class="muted">
          프로젝트 #{{ workspace }} · {{ sender ? '의뢰인' : '개발자' }}
          <template v-if="application"> · 공고 #{{ application.postingId }}</template>
        </p>
      </div>
      <div v-if="!historicalProposal" class="actions">
        <button type="button" :disabled="busy" @click="run(load)">최신 계약 상태 확인</button>
        <NegotiationClose v-if="phase === 'NEGOTIATING'" :workspace="workspace" :epoch="epoch"
          :direct="!selected" :disabled="busy || stale" @closed="phase = $event.phase; message = ''; error = ''" />
      </div>
    </header>
    <p v-if="busy" class="muted" role="status">계약 상태를 확인하는 중…</p>
    <p v-if="message" role="status" class="message">{{ message }}</p>
    <p v-if="error" role="alert" class="error">{{ error }}</p>
    <section v-if="historicalProposal" class="account-panel">
      <p>이전 계약안이에요. 최신 계약안을 열어 현재 응답 상태를 확인해 주세요.</p>
      <ContractPreview :proposal="historicalProposal" />
      <RouterLink :to="{ name: selected ? 'selected-contract' : 'initial-contract', params: route.params, query: { workspace: requestedWorkspaceId } }">현재 계약 협의 보기</RouterLink>
    </section>
    <template v-else>
    <DocumentPanel v-if="workspace && phase" :key="workspace" scope="workspace" :target-id="workspace"
      :upload-disabled="['NEGOTIATION_CLOSED', 'CLOSED_EARLY', 'CLOSED_NORMAL'].includes(phase)" />
    <p v-if="phase === 'NEGOTIATION_CLOSED'" role="status">종료된 협의입니다. 이 계약안을 더 이상 수정하거나 수락할 수 없어요.</p>
    <template v-else>
    <p v-if="invitation && !workspace">개발자가 초대를 수락하면 계약 협의를 열 수 있어요.</p>
    <section v-if="workspace && invitation" class="account-panel">
      <h2>{{ invitation.draftSnapshot.title }}</h2>
      <p class="muted">초대자 {{ invitation.senderNickname ?? '#' + invitation.senderId }} ({{ invitation.senderSide === 'DEVELOPER' ? '개발자' : '의뢰인' }})</p>
      <template v-if="(sender || invitation.status === 'ACCEPTED') && invitation.draftSnapshot.items">
        <p class="preserve">{{ invitation.draftSnapshot.brief }}</p>
        <InvitationRequirements :items="invitation.draftSnapshot.items" open />
      </template>
      <RouterLink class="button-link primary" v-if="proposal?.status === 'APPROVED'" :to="{ name:'projects', query:{ workspace } }">확정 계약과 납품 화면 열기</RouterLink>
      <p v-else-if="!sender && !proposal">의뢰인이 계약안을 제출하면 전체 조건을 확인할 수 있어요.</p>
    </section>
    <section v-if="application && workspace" class="account-panel">
      <h2>선정한 지원서 #{{ application.applicationId }}</h2>
      <p>최초 견적 {{ won(application.quoteAmountWon) }} / {{ application.durationDays }}일</p>
      <div class="source-grid">
        <div><h3>작업 계획</h3><p class="preserve">{{ application.workPlan }}</p></div>
        <div><h3>추가 비용 조건</h3><p class="preserve">{{ application.additionalCosts }}</p></div>
      </div>
      <RouterLink class="button-link primary" v-if="proposal?.status === 'APPROVED'" :to="{ name:'projects', query:{ workspace } }">확정 계약과 납품 화면 열기</RouterLink>
      <p v-else-if="!sender && !proposal">의뢰인이 계약안을 제출하면 전체 조건을 확인할 수 있어요.</p>
      <form v-if="mayEdit || mayRefreshReplies" class="fields" @submit.prevent="saveSelection(application)">
        <p v-if="mayRefreshReplies" role="alert">저장한 답변이 변경되었어요. 해당 항목의 최신 답변이나 원래 지원 범위를 선택해 다시 반영해 주세요.</p>
        <template v-if="draft">
          <h3>저장된 계약 범위 {{ won(draft.totalAmountWon) }} / {{ draft.durationDays }}일</h3>
          <div v-for="item in draft.items" :key="item.requirementId" class="scope-row">
            <h3>{{ item.title }} <span class="badge">{{ labels[item.scopeType] }}</span>
              <span v-if="item.replyId" class="badge">개발자 답변 반영됨</span>
            </h3>
            <p class="preserve">{{ item.text }}</p>
            <label v-if="item.replyId || replies.some(t => t.itemId === item.postingItemId)">
              포함할 답변
              <select :id="'reply-' + item.requirementId" v-model="choices[item.requirementId]" :disabled="busy" @change="checkSelection">
                <option v-if="item.replyId && !replies.some(t => t.latestReply?.replyId === item.replyId)" :value="item.replyId" disabled>이전 답변 · 다시 선택해 주세요</option>
                <option value="">원래 지원 범위 사용</option>
                <option v-for="(t, index) in replies.filter(t => t.itemId === item.postingItemId)" :key="t.threadId" :value="t.latestReply!.replyId">
                  답변 {{ index + 1 }} · 추가 {{ won(t.latestReply!.additionalAmountWon) }} · {{ t.latestReply!.additionalDays }}일
                </option>
              </select>
            </label>
            <div v-if="selectedReply(item)" class="reply-preview">
              <strong>개발자 답변</strong>
              <p class="preserve">{{ selectedReply(item)?.answer }}</p>
              <strong>계약에 포함할 내용</strong>
              <p class="preserve">{{ selectedReply(item)?.proposedTerm }}</p>
              <p>추가 금액 {{ won(selectedReply(item)!.additionalAmountWon) }} · 추가 기간 {{ selectedReply(item)?.additionalDays }}일</p>
            </div>
            <p v-else-if="item.scopeType === 'DEFERRED' && !replies.some(t => t.itemId === item.postingItemId)" class="muted">
              이 항목에 반영할 답변이 없어요. ‘지원자 확인’에서 개발자에게 작업 범위를 확인해 주세요.
            </p>
          </div>
          <div v-if="scopeEdited" class="reply-preview" aria-live="polite">
            <p>현재 계약 {{ won(draft.totalAmountWon) }} / {{ draft.durationDays }}일</p>
            <p v-if="selectionPreview"><strong>반영 후 예상 합계 {{ won(selectionPreview.amount) }} / {{ selectionPreview.days }}일</strong></p>
            <p v-else role="alert">합계를 저장할 수 없어요. 최신 답변과 추가 금액, 기간을 확인해 주세요.</p>
            <div class="actions">
              <button v-for="item in draft.items.filter(row => choices[row.requirementId] !== (row.replyId ?? ''))"
                :key="item.requirementId" type="button" class="button" @click="goToField('reply-' + item.requirementId)">
                {{ item.title }} 선택 위치로 이동
              </button>
            </div>
            <p>아직 저장하지 않았어요. 답변을 반영하면 검수와 지급 조건을 다시 입력해야 해요.</p>
          </div>
          <div v-else-if="!mayRefreshReplies && draft.items.some(item => item.replyId)" class="actions">
            <template v-for="item in draft.items.filter(row => row.replyId)" :key="item.requirementId">
              <button v-if="draft.items.some(row => row.scopeType === 'DEFERRED')" type="button" class="button"
                @click="goToField('reply-' + item.requirementId)">{{ item.title }} 반영 위치로 이동</button>
              <button v-else type="button" class="button" @click="goToField('criterion-' + item.requirementId)">
                {{ item.title }} 검수 기준으로 이동
              </button>
            </template>
          </div>
        </template>
        <button v-if="!draft || scopeEdited" class="button primary" :disabled="busy || (!!draft && !selectionPreview)">{{ draft ? '선택한 답변 반영' : '지원서로 계약 초안 만들기' }}</button>
      </form>
    </section>
    <form v-if="mayEdit && workspace && !selected" class="account-panel contract-grid" @input="scopeEdited = true" @submit.prevent="saveScope">
      <h2>계약 금액과 범위</h2>
      <label>계약 금액 (원)<input id="contract-amount" v-model.number="amount" type="number" required min="1" step="1" max="999999999999999">
        <span v-if="amount && !Number.isSafeInteger(amount)" role="alert">계약 금액은 소수점 없이 원 단위로 입력해 주세요.</span>
      </label>
      <label>작업 기간 (일)<input id="contract-days" v-model.number="duration" type="number" required min="1" step="1" max="36500">
        <span v-if="duration && !Number.isSafeInteger(duration)" role="alert">작업 기간은 소수점 없이 일 단위로 입력해 주세요.</span>
      </label>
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
    <form v-if="mayEdit && draft && criteria.length && !draft.items.some(item => item.scopeType === 'DEFERRED')" class="account-panel contract-grid" @input="termsEdited = true" @submit.prevent="saveTerms">
      <h2>검수와 지급 조건</h2>
      <label>부가세 처리<select v-model="terms.taxType" required><option value="">선택</option><option value="INCLUDED">포함</option><option value="EXCLUDED">별도</option><option value="EXEMPT">면세</option></select></label>
      <label>착수 방식<select v-model="terms.startMode" required><option value="">선택</option><option value="AGREED_START">착수일 협의</option><option value="FIXED_DATE">착수일 지정</option></select></label>
      <label v-if="terms.startMode === 'FIXED_DATE'">착수일<input v-model="terms.startDate" type="date" required></label>
      <label>검수 시작 조건<select v-model="terms.reviewStartRule" required><option value="">선택</option><option value="SUBMISSION">납품 제출일</option><option value="ACCESS_CONFIRMED">접근 확인일</option><option value="EXPLICIT_DATE">시작일 지정</option></select></label>
      <label v-if="terms.reviewStartRule === 'EXPLICIT_DATE'">검수 시작일<input v-model="terms.explicitReviewDate" type="date" required></label>
      <label>검수 기간 (일)<input v-model.number="terms.reviewDays" type="number" min="1" max="3650" required></label>
      <label>재검수 기간 (일)<input v-model.number="terms.recheckDays" type="number" min="1" max="3650" required></label>
      <label>약정 지급일 (선택)<input v-model="terms.paymentDueDate" type="date"></label>
      <h3>비용과 인도 조건</h3>
      <div v-for="{ key, label, hint } in termInputs" :key="key" class="contract-term">
        <label>{{ label }}
          <textarea :id="'term-' + key" v-model="terms[key]" :aria-describedby="'term-hint-' + key" maxlength="2000" rows="2" required></textarea>
        </label>
        <small :id="'term-hint-' + key" class="muted">{{ hint }}</small>
      </div>
      <h3>포함 항목별 검수 기준</h3>
      <fieldset v-for="item in criteria" :key="item.requirementId" class="fields" :id="'criterion-' + item.requirementId" tabindex="-1">
        <legend>검수 기준 · {{ draft.items.find(row => row.requirementId === item.requirementId)?.title }}</legend>
        <p class="preserve">
          <strong v-if="draft.items.find(row => row.requirementId === item.requirementId)?.replyId" class="badge">개발자 답변 반영됨</strong>
          {{ draft.items.find(row => row.requirementId === item.requirementId)?.text }}
        </p>
        <label>검수 주체<select v-model="item.inspectorType"><option value="CLIENT">의뢰인</option><option value="DEVELOPER">개발자</option><option value="EXTERNAL_REPORT">외부 보고서</option></select></label>
        <label>확인 방법<textarea v-model="item.method" rows="2" maxlength="2000" required></textarea></label>
        <label>예상 결과<textarea v-model="item.expectedResult" rows="2" maxlength="2000" required></textarea></label>
        <label>검수 환경<textarea v-model="item.environmentNote" rows="2" maxlength="2000" required></textarea></label>
      </fieldset>
      <button class="button primary" type="submit" :disabled="busy || scopeEdited">검수와 지급 조건 저장</button>
      <p v-if="scopeEdited && !selected">바꾼 금액과 작업 범위를 먼저 저장해 주세요.</p>
      <p v-else-if="scopeEdited">위에서 ‘선택한 답변 반영’을 눌러 계약 범위를 먼저 저장해 주세요.</p>
      <p v-else-if="termsEdited">변경한 조건을 저장하면 전체 계약안을 미리 볼 수 있어요.</p>
      <p v-else-if="draft.terms.supplement && !termsEdited">저장한 조건으로 전체 계약안을 미리 볼 수 있어요.</p>
      <button v-if="draft.terms.supplement" class="button" type="button" :disabled="busy || scopeEdited || termsEdited" @click="prepare">저장된 계약안 미리보기</button>
    </form>
    <p v-else-if="mayEdit && draft && draft.items.some(item => item.scopeType === 'DEFERRED')">
      {{ selected ? '미정 항목의 답변을 선택해 계약에 반영하면 검수 기준을 작성할 수 있어요.' : '미정 항목을 포함 또는 제외로 저장한 뒤 검수 기준을 작성해 주세요.' }}
    </p>
    <p v-else-if="mayEdit && draft && !criteria.length">검수 기준을 작성하려면 계약에 포함할 작업이 하나 이상 필요해요.</p>
    <section v-if="proposal" class="account-panel">
      <ContractPreview :proposal="proposal" />
      <p v-if="proposal.status === 'PENDING' && sender" class="muted">상대방이 이 계약안에 동의하면 계약이 확정돼요.</p>
      <form v-if="sender && proposal.basisCurrent && proposal.status === 'DRAFT' && !stale" class="fields" @submit.prevent="send">
        <button class="button" type="button" :disabled="busy" @click="editPrepared">계약안 다시 편집</button>
        <label>상대 응답 기한 (이 기기의 시간대)<input v-model="expiry" type="datetime-local" required></label>
        <label class="account-check"><input v-model="submit" type="checkbox"> 위 계약안 전체를 확인하고 이 버전으로 제출해요.</label>
        <button class="button primary" type="submit" :disabled="busy || !submit">계약안 제출</button>
      </form>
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
  </section>
</template>

<style scoped>
.initial-page { width: 100%; overflow-wrap: anywhere; }
.initial-page .account-panel { margin-bottom: 20px; }
.contract-heading, .actions { display: flex; align-items: center; flex-wrap: wrap; gap: 10px; }
.contract-heading { margin-top: 6px; }
.contract-heading .badge { background: var(--blue-light); color: var(--blue-dark); font-size: 14px; }
.initial-page .fields { display: grid; gap: 14px; }
.initial-page :is(.button, .button-link) { justify-self: start; }
.source-grid, .contract-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 16px; }
.source-grid > div { background: var(--soft); padding: 16px; border-radius: 10px; }
.source-grid h3, .scope-row h3 { font-size: 16px; margin-bottom: 6px; }
.scope-row { border-top: 1px solid var(--line); padding-top: 16px; }
.scope-row label { margin-top: 10px; }
.scope-row, .scope-row label, .scope-row select { min-width: 0; max-width: 100%; }
.reply-preview { background: var(--soft); margin-top: 10px; padding: 14px; border-radius: 10px; }
.reply-preview p { margin: 4px 0 12px; white-space: pre-wrap; overflow-wrap: anywhere; }
.reply-preview p:last-child { margin-bottom: 0; }
.initial-page .contract-grid > :not(label, .contract-term) { grid-column: 1 / -1; }
.contract-term { display: grid; align-content: start; gap: 6px; min-width: 0; }
.contract-grid > h3 { border-top: 1px solid var(--line); padding-top: 20px; margin-top: 8px; }
.contract-grid fieldset { min-width: 0; border: 1px solid var(--line); border-radius: 10px; padding: 16px; }
.contract-grid legend { max-width: 100%; font-weight: 700; color: var(--blue-dark); padding-inline: 6px; }
.contract-grid .preserve { color: var(--reading); }
@media (min-width: 900px) {
  .contract-grid fieldset { grid-template-columns: repeat(3, minmax(0,1fr)); align-items: start; }
  .contract-grid fieldset > p { grid-column: 1 / 3; }
  .contract-grid fieldset:not(:has(p)) { grid-template-columns: minmax(0,1fr) minmax(0,2fr); }
}
@media (max-width: 760px) {
  .source-grid, .contract-grid { grid-template-columns: minmax(0, 1fr); }
  .initial-page .page-head { flex-wrap: wrap; }
  .contract-grid fieldset { padding: 12px; }
}
</style>

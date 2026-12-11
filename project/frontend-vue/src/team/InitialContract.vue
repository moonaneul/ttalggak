<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import { ApiError, currentMember, currentProject } from './change-api'
import {
  copyInitialDraft, decideProposal, getInvitation, getProposal, latestInitial, prepareProposal, proposals,
  saveDirectDraft, submitProposal, supplementDraft,
} from './intake-api'
import type { InitialDraft, Invitation, Proposal, Scope } from './intake-api'

import { applyReplies, getApplication, latestOffer, startContract, threads } from './recruitment'
import type { Application, Offer, Thread } from './recruitment'

const route = useRoute()
const selected = route.name === 'selected-contract'
const application = ref<Application>()
const offer = ref<Offer | null>()
const replies = ref<Thread[]>([])
const choices = ref<Record<string,string>>({})
const invitation = ref<Invitation | null>(null)
const draft = ref<InitialDraft | null>(null)
const proposal = ref<Proposal | null>(null)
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
const amount = ref<number | null>(null)
const duration = ref<number | null>(null)
const scope = ref<{ draftItemId: string; title: string; text: string; excluded: boolean; scopeType: Scope }[]>([])
const criteria = ref<{ requirementId: string; inspectorType: string; method: string; expectedResult: string; environmentNote: string }[]>([])
const termInputs = [
  { key: 'paymentClause', label: '지급 조건' }, { key: 'additionalCosts', label: '추가 비용 기준' },
  { key: 'sourceCodeClause', label: '소스코드와 자료 인도 조건' }, { key: 'defectSupportClause', label: '오류 대응 조건' },
  { key: 'cancellationClause', label: '중도 종료 조건' },
] as const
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
const mayCopy = computed(() => sender.value && !stale.value && phase.value === 'NEGOTIATING' &&
  draft.value?.status === 'FROZEN' && !!proposal.value && ['REJECTED', 'WITHDRAWN', 'STALE'].includes(proposal.value.status))
const labels: Record<string, string> = {
  DRAFT: '제출 전', PENDING: '상대 확인 대기', APPROVED: '양측 확인 완료', REJECTED: '거절됨',
  WITHDRAWN: '철회됨', STALE: '다시 작성 필요', INCLUDED: '포함', EXCLUDED: '제외', DEFERRED: '미정',
  INCLUDED_TAX: '부가세 포함', EXCLUDED_TAX: '부가세 별도', EXEMPT: '면세',
  AGREED_START: '협의한 날부터', FIXED_DATE: '지정 착수일', SUBMISSION: '납품 제출일',
  ACCESS_CONFIRMED: '접근 확인일', EXPLICIT_DATE: '지정 검수 시작일', CLIENT: '의뢰인', DEVELOPER: '개발자', EXTERNAL_REPORT: '외부 보고서',
  SUBMIT: '제출 확인', ACCEPT: '수락', REJECT: '거절', WITHDRAW: '철회',
}
const scheduleLabels: Record<string,string> = {
  taxType: '세금 기준', startMode: '착수 방식', startDate: '착수일', deliveryDueDate: '납품 예정일',
  reviewDays: '검수 기간(일)', recheckDays: '재검수 기간(일)', reviewStartRule: '검수 기산점', explicitReviewDate: '검수 시작일',
}
const keyValue = ref<{ value: string; key: string } | null>(null)
function key(action: string, input: unknown) {
  const value = JSON.stringify([action, input])
  if (keyValue.value?.value !== value) keyValue.value = { value, key: crypto.randomUUID() }
  return keyValue.value.key
}
const won = (value: number) => new Intl.NumberFormat('ko-KR').format(value) + '원'
function scheduleValue(name: string, value: string | number) {
  if (name === 'taxType') return labels[String(value) + '_TAX'] ?? labels[value] ?? value
  return labels[value] ?? value
}
function environmentNote(source: string) {
  try { return String(JSON.parse(source).note ?? '') }
  catch { return source }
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
async function load() {
  memberId.value = (await currentMember()).memberId
  const id = String(route.params.id)
  if (selected) {
    const [app, latest, list] = await Promise.all([getApplication(id), latestOffer(id), threads(id)])
    application.value = app
    offer.value = latest
    replies.value = list.filter(t => t.basisCurrent && t.status === 'ANSWERED' && t.latestReply)
    if (!latest?.workspaceId || latest.status !== 'ACCEPTED') throw new ApiError(409, 'STATE_CONFLICT')
  } else {
    invitation.value = await getInvitation(id)
  }
  if (!workspace.value) return
  const [project, latest, results] = await Promise.all([currentProject(workspace.value), latestInitial(workspace.value), proposals(workspace.value)])
  if (latest && latest.stateEpoch !== project.stateEpoch) throw new ApiError(409, 'STALE_REVISION')
  phase.value = project.phase
  epoch.value = project.stateEpoch
  draft.value = latest
  let page = results
  const matches = (item: Proposal) => latest ? item.revisionId === latest.revisionId :
    item.status === 'APPROVED' && !item.contract.terms.change &&
      (selected ? item.contract.terms.applicationRevisionId === application.value?.applicationRevisionId
        : item.contract.terms.invitationId === invitation.value?.invitationId)
  while (page.nextCursor && !page.items.some(matches)) page = await proposals(workspace.value, page.nextCursor)
  proposal.value = page.items.find(matches) ?? null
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
    stale.value ||= ['STALE_REVISION', 'STATE_CONFLICT', 'IDEMPOTENCY_EXPIRED'].includes(code)
    error.value = ({
      STALE_REVISION: '계약 기준이 바뀌었어요. 최신 계약안을 다시 열어 확인해 주세요.',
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
  if (!mayEdit.value) return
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
  <main class="account-page initial-page">
    <RouterLink v-if="selected" to="/recruitment">공개 모집</RouterLink>
    <RouterLink v-else :to="{ name:'intake' }">의뢰와 초대</RouterLink>
    <h1>최초 계약 협의</h1>
    <p v-if="message" role="status">{{ message }}</p>
    <p v-if="error" role="alert" class="account-error">{{ error }}</p>
    <button class="button" type="button" :disabled="busy" @click="run(load)">최신 계약 상태 확인</button>
    <p v-if="invitation && !workspace">개발자가 초대를 수락하면 계약 협의를 열 수 있어요.</p>
    <section v-if="workspace && invitation" class="account-panel">
      <h2>{{ invitation.draftSnapshot.title }}</h2>
      <p>{{ invitation.draftSnapshot.brief }}</p>
      <RouterLink v-if="proposal?.status === 'APPROVED'" :to="{ name:'projects', query:{ workspace } }">확정 계약과 납품 화면 열기</RouterLink>
      <p v-else-if="!sender && !proposal">의뢰인이 계약안을 제출하면 전체 조건을 확인할 수 있어요.</p>
    </section>
    <section v-if="application && workspace" class="account-panel">
      <h2>선정한 지원서 #{{ application.applicationId }}</h2>
      <p>최초 견적 {{ won(application.quoteAmountWon) }} / {{ application.durationDays }}일</p>
      <p>{{ application.workPlan }} / 추가 비용 조건 — {{ application.additionalCosts }}</p>
      <RouterLink v-if="proposal?.status === 'APPROVED'" :to="{ name:'projects', query:{ workspace } }">확정 계약과 납품 화면 열기</RouterLink>
      <p v-else-if="!sender && !proposal">의뢰인이 계약안을 제출하면 전체 조건을 확인할 수 있어요.</p>
      <form v-if="mayEdit" @submit.prevent="saveSelection(application)">
        <template v-if="draft">
          <h3>저장된 계약 범위 {{ won(draft.totalAmountWon) }} / {{ draft.durationDays }}일</h3>
          <div v-for="item in draft.items" :key="item.requirementId">
            <p>{{ item.title }} ({{ labels[item.scopeType] }}) — {{ item.text }}</p>
            <label v-if="replies.some(t => t.itemId === item.postingItemId)">
              포함할 답변
              <select v-model="choices[item.requirementId]" @change="scopeEdited = true">
                <option value="">원래 지원 범위 사용</option>
                <option v-for="t in replies.filter(t => t.itemId === item.postingItemId)" :key="t.threadId" :value="t.latestReply!.replyId">
                  {{ t.latestReply!.proposedTerm }} (+{{ won(t.latestReply!.additionalAmountWon) }}, +{{ t.latestReply!.additionalDays }}일)
                </option>
              </select>
            </label>
          </div>
          <p v-if="draft.items.some(i => i.scopeType === 'DEFERRED')">미정 항목은 지원자의 답변을 선택해 범위를 확정해 주세요.</p>
          <p v-if="scopeEdited">범위를 저장한 뒤 검수와 지급 조건을 다시 입력해 주세요.</p>
        </template>
        <button v-if="!draft || scopeEdited" class="button primary" :disabled="busy">{{ draft ? '선택한 답변 반영' : '지원서로 계약 초안 만들기' }}</button>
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
    <form v-if="mayEdit && draft && criteria.length && !draft.items.some(item => item.scopeType === 'DEFERRED')" class="account-panel" @input="termsEdited = true" @submit.prevent="saveTerms">
      <h2>검수와 지급 조건</h2>
      <label>부가세 처리<select v-model="terms.taxType" required><option value="">선택</option><option value="INCLUDED">포함</option><option value="EXCLUDED">별도</option><option value="EXEMPT">면세</option></select></label>
      <label>착수 방식<select v-model="terms.startMode" required><option value="">선택</option><option value="AGREED_START">착수일 협의</option><option value="FIXED_DATE">착수일 지정</option></select></label>
      <label v-if="terms.startMode === 'FIXED_DATE'">착수일<input v-model="terms.startDate" type="date" required></label>
      <label>검수 시작 조건<select v-model="terms.reviewStartRule" required><option value="">선택</option><option value="SUBMISSION">납품 제출일</option><option value="ACCESS_CONFIRMED">접근 확인일</option><option value="EXPLICIT_DATE">시작일 지정</option></select></label>
      <label v-if="terms.reviewStartRule === 'EXPLICIT_DATE'">검수 시작일<input v-model="terms.explicitReviewDate" type="date" required></label>
      <label>검수 기간 (일)<input v-model.number="terms.reviewDays" type="number" min="1" max="3650" required></label>
      <label>재검수 기간 (일)<input v-model.number="terms.recheckDays" type="number" min="1" max="3650" required></label>
      <label>약정 지급일 (선택)<input v-model="terms.paymentDueDate" type="date"></label>
      <label v-for="{key,label} in termInputs" :key="key">{{ label }}<textarea v-model="terms[key]" maxlength="2000" rows="2" required></textarea></label>
      <fieldset v-for="item in criteria" :key="item.requirementId" class="fields">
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
      <h2>전체 계약안</h2>
      <p>의뢰인 회원 #{{ proposal.contract.parties.clientId }} · 개발자 회원 #{{ proposal.contract.parties.developerId }}</p>
      <p>{{ labels[proposal.status] ?? proposal.status }} · {{ won(proposal.contract.amountWon) }} · 작업 기간 {{ proposal.contract.durationDays }}일</p>
      <p v-if="proposal.expiresAt">응답 기한 {{ new Date(proposal.expiresAt).toLocaleString('ko-KR', { timeZone:'Asia/Seoul' }) }} (한국 시간)</p>
      <ul><li v-for="item in proposal.contract.items" :key="item.requirementId">
        {{ labels[item.scopeType] }} · <strong>{{ item.title ?? item.name }}</strong> · {{ item.description }}
      </li></ul>
      <dl>
        <template v-for="(label,name) in scheduleLabels" :key="name">
          <template v-if="proposal.contract.scheduleAndReview[name] !== null && proposal.contract.scheduleAndReview[name] !== undefined">
            <dt>{{ label }}</dt><dd>{{ scheduleValue(name, proposal.contract.scheduleAndReview[name]!) }}</dd>
          </template>
        </template>
        <template v-for="{key,label} in termInputs" :key="key">
          <template v-if="proposal.contract.terms.supplement?.[key]"><dt>{{ label }}</dt><dd>{{ proposal.contract.terms.supplement?.[key] }}</dd></template>
        </template>
      </dl>
      <ul><li v-for="item in proposal.contract.payments" :key="item.sequenceNo">
        {{ won(item.amount) }} · {{ item.conditionText }}<template v-if="item.dueDate"> · 약정 지급일 {{ item.dueDate }}</template>
      </li></ul>
      <h3>검수 기준</h3>
      <ul><li v-for="item in proposal.contract.criteria" :key="item.id">
        <strong>{{ proposal.contract.items.find(row => row.requirementId === item.requirementId)?.name }}</strong> · {{ labels[item.inspectorType] }}
        <div>{{ item.method }} · {{ item.expectedResult }}<template v-if="environmentNote(item.environmentJson)"> · {{ environmentNote(item.environmentJson) }}</template> <small v-if="item.isRequired">필수</small></div>
      </li></ul>
      <details><summary>계약안 저장 원문</summary><pre>{{ JSON.stringify(proposal.contract, null, 2) }}</pre></details>
      <details><summary>계약안 식별 정보와 응답 기록</summary>
        <p>계약안 해시 <code>{{ proposal.snapshotHash }}</code></p>
        <p v-for="(item,index) in proposal.decisions" :key="index">
          {{ labels[item.action] ?? item.action }} · {{ item.actorId }} · {{ new Date(item.createdAt).toLocaleString('ko-KR', { timeZone:'Asia/Seoul' }) }}
        </p>
      </details>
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
dl { display: grid; grid-template-columns: minmax(6.25rem, max-content) 1fr; gap: .3rem .6rem; }
dd { margin: 0; white-space: pre-wrap; }
pre { overflow: auto; max-height: 18rem; white-space: pre-wrap; overflow-wrap: anywhere; }
</style>

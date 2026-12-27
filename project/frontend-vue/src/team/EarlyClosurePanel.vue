<script setup lang="ts">
import { displayText } from "./display-label"
import { computed, onMounted, reactive, ref } from 'vue'
import { errorMessage } from './policy-api'
import { won } from './contract-format'
import { decideClosure, earlyClosure, proposeClosure } from './early-closure-api'
import type { ClosureDecision, ClosureProposal, ClosureState, ClosureTerms } from './early-closure-api'

const props = defineProps<{ workspaceId: string; archived: boolean; initialProposal?: string }>()
const emit = defineEmits<{ closed: [workspaceId: string] }>()
const state = ref<ClosureState>()
const terms = reactive<ClosureTerms>({ reason: '', remainingIssues: '', issueAgreement: '', paymentAgreement: '' })
const confirmedProposal = ref(false)
const confirmedResponse = ref(false)
const busy = ref(false)
const error = ref('')
const notice = ref('')
const history = ref(props.initialProposal)
const proposal = computed(() => state.value?.proposal)
const basis = computed(() => proposal.value?.snapshot.basis ?? state.value?.basis)
const currentOffer = computed(() => proposal.value?.status === 'PENDING' && proposal.value.basisCurrent)
const canWrite = computed(() => !props.archived && !!state.value?.basis && !history.value)
const canPropose = computed(() => canWrite.value && !currentOffer.value)
const needsIssuePlan = computed(() => Boolean(terms.remainingIssues.trim() || state.value?.basis?.outstandingRequests.length))
const labels = { PENDING: '응답 대기', APPROVED: '합의 완료', REJECTED: '거절', WITHDRAWN: '철회', STALE: '기준 변경' }
const paymentLabels: Record<string, string> = { CONFIRMED: '수령 확인', PENDING: '수령 대기', DISPUTED: '재확인 요청' }
const decisionLabels: Record<string, string> = { SUBMIT: '제안자 확인', ACCEPT: '상대방 동의', REJECT: '상대방 거절', WITHDRAW: '제안자 철회' }
const time = new Intl.DateTimeFormat('ko-KR', { dateStyle: 'medium', timeStyle: 'short', timeZone: 'Asia/Seoul' })
let attempt: { signature: string; key: string } | undefined

function key(input: unknown) {
  const signature = JSON.stringify(input)
  if (attempt?.signature !== signature) attempt = { signature, key: crypto.randomUUID() }
  return attempt.key
}

async function run(work: () => Promise<void>) {
  if (busy.value) return
  busy.value = true
  error.value = ''
  notice.value = ''
  try { await work() }
  catch (cause) { error.value = errorMessage(cause) }
  finally { busy.value = false }
}

function load(latest = false) {
  return run(async () => {
    state.value = await earlyClosure(props.workspaceId, latest ? undefined : history.value)
    if (latest) history.value = undefined
    confirmedProposal.value = confirmedResponse.value = false
  })
}

function propose() {
  const current = state.value
  if (!canPropose.value || !confirmedProposal.value || !current?.basis || !current.basisHash) return
  const input = { reason: terms.reason.trim(), remainingIssues: terms.remainingIssues.trim(),
    issueAgreement: terms.issueAgreement.trim(), paymentAgreement: terms.paymentAgreement.trim(),
    expectedEpoch: current.basis.epoch, expectedBasisHash: current.basisHash }
  if (!input.reason || !input.paymentAgreement || (needsIssuePlan.value && !input.issueAgreement)) return
  return run(async () => {
    const offer = await proposeClosure(props.workspaceId, input, key(['propose', input]))
    state.value = { ...current, proposal: offer }
    Object.assign(terms, { reason: '', remainingIssues: '', issueAgreement: '', paymentAgreement: '' })
    confirmedProposal.value = confirmedResponse.value = false
    attempt = undefined
    notice.value = '상대방에게 중도 종료안을 보냈어요.'
  })
}

function respond(offer: ClosureProposal, decision: ClosureDecision) {
  const current = state.value
  if (props.archived || !current?.basis || offer.status !== 'PENDING' || !confirmedResponse.value
    || (decision === 'ACCEPT' && !offer.basisCurrent)) return
  return run(async () => {
    const result = await decideClosure(props.workspaceId, offer, decision, key([offer.id, offer.snapshotHash, decision]))
    state.value = { ...current, proposal: result }
    if (result.status === 'APPROVED') {
      state.value = { phase: 'CLOSED_EARLY', basis: null, basisHash: null, proposal: result }
      emit('closed', props.workspaceId)
    }
    confirmedProposal.value = confirmedResponse.value = false
    attempt = undefined
    if (result.status === 'APPROVED') notice.value = '두 분이 합의해 프로젝트를 중도 종료했어요.'
    else if (result.status === 'WITHDRAWN') notice.value = '중도 종료안을 철회했어요.'
    else if (result.status === 'REJECTED') notice.value = '중도 종료안을 거절했어요.'
    else notice.value = '중도 종료안의 상태가 바뀌었어요.'
  })
}

onMounted(() => { void load() })
</script>

<template>
  <section class="panel fields">
    <div class="section-heading">
      <h2>중도 종료</h2>
      <button type="button" :disabled="busy" @click="load(true)">{{ history ? '최근 종료안 보기' : '최신 상태 불러오기' }}</button>
    </div>
    <p v-if="error" class="error" role="alert">{{ error }}</p>
    <p v-if="notice" role="status">{{ notice }}</p>
    <p v-if="state && !basis">아직 중도 종료 제안이 없어요.</p>
    <template v-if="basis">
      <h3>{{ proposal ? '제안 당시 계약·지급 내역' : '현재 계약·지급 내역' }}</h3>
      <dl class="facts">
        <div><dt>확정 계약</dt><dd>v{{ basis.version }}</dd></div>
        <div><dt>계약 총액</dt><dd>{{ won(basis.agreedWon) }}</dd></div>
        <div><dt>수령 확인 금액</dt><dd>{{ won(basis.receivedWon) }}</dd></div>
        <div><dt>기존 계약의 미수령 잔액</dt><dd>{{ won(basis.remainingWon) }}</dd></div>
      </dl>
      <ul v-if="basis.payments.length">
        <li v-for="payment in basis.payments" :key="payment.paymentId">
          지급 #{{ payment.paymentId }} {{ won(payment.amountWon) }} · {{ paymentLabels[payment.status] ?? payment.status }}
        </li>
      </ul>
      <template v-if="basis.outstandingRequests.length">
        <h4>미처리 요청</h4>
        <ul><li v-for="request in basis.outstandingRequests" :key="request.requestId">#{{ request.requestId }} {{ displayText(request.description) }}</li></ul>
      </template>
    </template>
    <section v-if="proposal" class="fields">
      <h3>중도 종료안 #{{ proposal.id }} <span class="badge">{{ labels[proposal.status] }}</span></h3>
      <dl class="facts">
        <div><dt>종료 사유</dt><dd class="preserve">{{ proposal.snapshot.reason }}</dd></div>
        <div v-if="proposal.snapshot.remainingIssues"><dt>남은 쟁점</dt><dd class="preserve">{{ proposal.snapshot.remainingIssues }}</dd></div>
        <div v-if="proposal.snapshot.issueAgreement"><dt>쟁점 처리 합의</dt><dd class="preserve">{{ proposal.snapshot.issueAgreement }}</dd></div>
        <div><dt>미지급금 처리 합의</dt><dd class="preserve">{{ proposal.snapshot.paymentAgreement }}</dd></div>
      </dl>
      <ul aria-label="양측 확인 기록">
        <li v-for="decision in proposal.decisions" :key="decision.action">
          {{ decisionLabels[decision.action] ?? decision.action }} · {{ time.format(new Date(decision.createdAt)) }}
        </li>
      </ul>
      <p v-if="proposal.status === 'PENDING' && !proposal.basisCurrent">계약·검수·지급 기준이 바뀌었어요. 종료안을 다시 작성하세요.</p>
      <template v-if="state?.basis && !archived && proposal.status === 'PENDING'">
        <label class="inline"><input v-model="confirmedResponse" type="checkbox" :disabled="busy"> 중도 종료안의 내용과 제가 선택할 답변을 확인했어요.</label>
        <div class="actions">
          <button v-if="proposal.mine" type="button" :disabled="busy || !confirmedResponse" @click="respond(proposal, 'WITHDRAW')">종료안 철회</button>
          <template v-else>
            <button class="primary" type="button" :disabled="busy || !confirmedResponse || !proposal.basisCurrent" @click="respond(proposal, 'ACCEPT')">동의하고 중도 종료</button>
            <button type="button" :disabled="busy || !confirmedResponse" @click="respond(proposal, 'REJECT')">종료안 거절</button>
          </template>
        </div>
      </template>
    </section>
    <form v-if="canPropose" class="fields" @submit.prevent="propose">
      <h3>새 중도 종료안</h3>
      <template v-if="proposal && state?.basis">
        <p>현재 계약 v{{ state.basis.version }} · 수령 확인 {{ won(state.basis.receivedWon) }} · 미수령 잔액 {{ won(state.basis.remainingWon) }}</p>
        <ul v-if="state.basis.outstandingRequests.length" aria-label="현재 미처리 요청">
          <li v-for="request in state.basis.outstandingRequests" :key="request.requestId">#{{ request.requestId }} {{ displayText(request.description) }}</li>
        </ul>
      </template>
      <label>종료 사유<textarea v-model="terms.reason" rows="2" maxlength="2000" required :disabled="busy" /></label>
      <label>남은 쟁점<textarea placeholder="검수 결과를 참고해 아직 합의되지 않은 내용을 직접 적어 주세요." v-model="terms.remainingIssues" rows="2" maxlength="2000" :disabled="busy" /></label>
      <label>쟁점 처리 합의<textarea v-model="terms.issueAgreement" rows="2" maxlength="2000" :required="needsIssuePlan" :disabled="busy" /></label>
      <label>미지급금 처리 합의<textarea v-model="terms.paymentAgreement" rows="2" maxlength="2000" required :disabled="busy" /></label>
      <label class="inline"><input v-model="confirmedProposal" type="checkbox" required :disabled="busy"> 이 내용을 확인하고 상대방에게 제안해요.</label>
      <button class="primary" type="submit" :disabled="busy || !confirmedProposal">중도 종료안 보내기</button>
    </form>
  </section>
</template>

<style scoped>
.preserve { white-space: pre-wrap; overflow-wrap: anywhere; }
</style>

<script setup lang="ts">
import FeedbackPanel from './FeedbackPanel.vue'
import ProjectCompletionSummary from './ProjectCompletionSummary.vue'
import { computed, nextTick, onMounted, ref } from 'vue'
import {
  ApiError, completeProject, completeSettlement, currentProject, getCompletion, getSettlement, listInspections,
  recordExternalPayment, recordReceipt, startSettlement,
} from './change-api'
import type { Agreement, Completion, Inspection, PaymentRecord, Settlement } from './change-api'
import { won } from './contract-format'

const props = defineProps<{
  workspaceId: string
  agreement: Agreement
  side: string
  archived: boolean
  initialPayment?: string
  showSettlement?: boolean
  showCompletion: boolean
  showFeedback: boolean
}>()
const emit = defineEmits<{ 'phase-updated': []; completed: [workspaceId: string] }>()
const panel = ref<HTMLElement>()
const completionHeading = ref<HTMLElement>()
const phase = ref('')
const basis = ref<Inspection | null>(null)
const row = ref<Settlement | null>(null)
const completed = ref<Completion | null>(null)
const busy = ref(false)
const fresh = ref(false)
const error = ref('')
const message = ref('')
const amount = ref<number | ''>('')
const paidOn = ref('')
const memo = ref('')
const evidenceUrl = ref('')
const replacement = ref('')
const reason = ref('')
const receiptAcknowledged = ref(false)
const finishAcknowledged = ref(false)
const endAcknowledged = ref(false)
let attempt: { signature: string; key: string } | undefined

const seoulDate = new Intl.DateTimeFormat('sv-SE', { timeZone: 'Asia/Seoul' })
const today = ref(seoulDate.format(new Date()))
const client = computed(() => props.side === 'CLIENT')
const open = computed(() => fresh.value && !props.archived && phase.value === 'REVIEW_ACCEPTED')
const mutable = computed(() => open.value && row.value?.basisCurrent && row.value.agreementHash === props.agreement.snapshotHash)
const pending = computed(() => row.value?.payments.find(item => item.status === 'PENDING'))
const disputes = computed(() => {
  const payments = row.value?.payments ?? []
  const replaced = new Set(payments.map(item => item.supersedesRecordId))
  return payments.filter(item => item.status === 'DISPUTED' && !replaced.has(item.paymentRecordId))
})
const canPay = computed(() => mutable.value && client.value && row.value?.status === 'OPEN' && !pending.value && row.value.remainingWon > 0)
const completeReady = computed(() => mutable.value && client.value && row.value?.status === 'OPEN'
  && row.value.remainingWon === 0 && row.value.pendingTotalWon === 0 && row.value.unresolvedDisputes === 0)
const stage = computed(() => {
  if (!fresh.value || busy.value) return ''
  if (phase.value === 'CLOSED_NORMAL' && completed.value) return '프로젝트 종료'
  if (row.value?.status === 'COMPLETE') return '정산 완료'
  if (pending.value) return '수령 확인 대기'
  if (disputes.value.length) return '지급 재확인 필요'
  if (row.value?.status === 'OPEN' && row.value.remainingWon === 0) return '전액 수령 확인'
  if (row.value) return '정산 진행 중'
  if (basis.value) return '검수 합격'
  return ''
})
const dueNotice = computed(() => {
  const schedule = props.agreement.contract.payments
  if (schedule?.length !== 1 || !schedule[0].dueDate) return null
  const awaitingPayment = row.value
    ? mutable.value && row.value.status === 'OPEN' && row.value.remainingWon > 0 && !pending.value && !disputes.value.length
    : open.value && !!basis.value
  if (!awaitingPayment) return null
  const dueDate = schedule[0].dueDate
  if (dueDate < today.value) return { text: '약정 지급일 지남', state: 'EXPIRED' }
  if (dueDate === today.value) return { text: '오늘이 약정 지급일', state: 'PENDING' }
  return null
})
const labels: Record<PaymentRecord['status'], string> = { PENDING: '수령 확인 대기', CONFIRMED: '수령 확인', DISPUTED: '재확인 요청' }

function commandKey(action: string, data: unknown) {
  const signature = JSON.stringify([action, data])
  if (attempt?.signature !== signature) attempt = { signature, key: crypto.randomUUID() }
  return attempt.key
}

async function run(work: () => Promise<void>, success?: string) {
  if (busy.value) return
  busy.value = true
  message.value = error.value = ''
  try {
    await work()
    if (success) { message.value = success; emit('phase-updated') }
  } catch (cause) {
    const code = cause instanceof ApiError ? cause.code : ''
    if (['STALE_REVISION', 'STATE_CONFLICT', 'IDEMPOTENCY_CONFLICT', 'IDEMPOTENCY_EXPIRED'].includes(code)) fresh.value = false
    error.value = ({
      STALE_REVISION: '정산 또는 프로젝트 기준이 바뀌었어요. 최신 상태를 다시 확인해 주세요.',
      STATE_CONFLICT: '정산 상태가 바뀌었어요. 최신 상태와 수령 확인 기록을 확인해 주세요.',
      UNFINISHED_WORK_REQUESTS: '‘변경 협의’에서 남은 요청을 처리하거나 취소한 다음 프로젝트 완료를 기록해 주세요.',
      SUMMARY_TOO_LARGE: '완료 이력의 크기를 확인해야 해요. 프로젝트는 완료 처리되지 않았어요.',
      VALIDATION_FAILED: '금액, 지급일, 증빙 링크 또는 재확인 사유를 확인해 주세요.',
    } as Record<string, string>)[code] ?? '요청을 처리하지 못했어요. 기록을 확인하거나 다시 시도해 주세요.'
  } finally { busy.value = false }
}

function showCompleted(result: Completion) {
  completed.value = result
  row.value = result.summary.settlement
  phase.value = 'CLOSED_NORMAL'
  emit('completed', result.workspaceId)
}

async function load() {
  fresh.value = false
  today.value = seoulDate.format(new Date())
  replacement.value = reason.value = ''
  receiptAcknowledged.value = finishAcknowledged.value = endAcknowledged.value = false
  const workspace = await currentProject(props.workspaceId)
  phase.value = workspace.phase
  basis.value = null
  if (workspace.phase === 'CLOSED_NORMAL') {
    showCompleted(await getCompletion(props.workspaceId))
    fresh.value = true
    return
  }
  completed.value = null
  if (workspace.phase !== 'REVIEW_ACCEPTED') {
    row.value = null
    fresh.value = true
    return
  }
  row.value = await getSettlement(props.workspaceId).catch(error => {
    if (error instanceof ApiError && error.status === 404) return null
    throw error
  })
  if (!row.value && workspace.currentRevisionId === props.agreement.revisionId) {
    const { items } = await listInspections(props.workspaceId)
    basis.value = items.find(item => item.basisCurrent && item.status === 'ACCEPTED' &&
      item.deliveryId === workspace.currentDeliveryId && item.revisionId === workspace.currentRevisionId) ?? null
  }
  fresh.value = row.value ? row.value.stateEpoch === workspace.stateEpoch : !basis.value || basis.value.stateEpoch === workspace.stateEpoch
  if (!fresh.value) throw new ApiError(409, 'STALE_REVISION')
}

onMounted(async () => {
  await run(load)
  if (props.showSettlement) {
    await nextTick()
    panel.value?.focus()
    return
  }
  if (!fresh.value) return
  const payment = row.value?.payments.find(item => item.paymentRecordId === props.initialPayment)
  if (payment && canPay.value && disputes.value.includes(payment)) replacement.value = payment.paymentRecordId
  await nextTick()
  if (payment) {
    panel.value?.querySelector<HTMLElement>('#settlement-payment-' + payment.paymentRecordId)?.focus()
  } else if (props.showCompletion) {
    completionHeading.value?.focus()
  }
})

function start() {
  const inspection = basis.value
  if (!open.value || !client.value || !inspection) return
  return run(async () => {
    row.value = await startSettlement(props.workspaceId, props.agreement, inspection,
      commandKey('start', [inspection.inspectionId, inspection.rowVersion, inspection.stateEpoch]))
    basis.value = null
  }, '정산을 시작했어요.')
}

function pay() {
  const current = row.value
  if (!current || !canPay.value || typeof amount.value !== 'number' || !Number.isSafeInteger(amount.value)
    || amount.value < 1 || amount.value > current.remainingWon || !memo.value.trim()) return
  if (disputes.value.length && !disputes.value.some(item => item.paymentRecordId === replacement.value)) return
  const input = { amountWon: amount.value, paidOn: paidOn.value, methodMemo: memo.value.trim(), supersedesRecordId: replacement.value || null, evidenceUrl: evidenceUrl.value.trim() || undefined }
  return run(async () => {
    row.value = await recordExternalPayment(current, input, commandKey('pay', [current.stateEpoch, input]))
    amount.value = paidOn.value = memo.value = evidenceUrl.value = replacement.value = ''
  }, '외부 지급 기록을 저장했어요.')
}

function receipt(decision: 'CONFIRM' | 'DISPUTE') {
  const current = row.value
  const payment = pending.value
  const explanation = decision === 'DISPUTE' ? reason.value.trim() : null
  if (!current || !payment || !mutable.value || props.side !== 'DEVELOPER'
    || (decision === 'CONFIRM' ? !receiptAcknowledged.value : !explanation)) return
  return run(async () => {
    row.value = await recordReceipt(current, payment, decision, explanation,
      commandKey(decision, [current.stateEpoch, payment.paymentRecordId, payment.rowVersion, explanation]))
    reason.value = ''
    receiptAcknowledged.value = false
  }, decision === 'CONFIRM' ? '실제 수령 확인을 기록했어요.' : '지급 내역 재확인을 요청했어요.')
}

function finish() {
  const current = row.value
  if (!current || !completeReady.value || !finishAcknowledged.value) return
  return run(async () => {
    row.value = await completeSettlement(current, commandKey('settlement', current.stateEpoch))
    finishAcknowledged.value = false
  }, '정산 완료를 기록했어요.')
}

function closeProject() {
  const current = row.value
  if (!current || !mutable.value || !client.value || current.status !== 'COMPLETE' || !endAcknowledged.value) return
  return run(async () => {
    showCompleted(await completeProject(props.workspaceId, current, commandKey('project', current.stateEpoch)))
    endAcknowledged.value = false
    await nextTick()
    completionHeading.value?.focus()
  }, '프로젝트 완료 이력을 저장했어요.')
}
</script>

<template>
  <section ref="panel" class="settlement fields" aria-labelledby="settlement-title" tabindex="-1">
    <header class="settlement-heading">
      <div>
        <h2 id="settlement-title">외부 지급과 정산</h2>
        <span v-if="stage" class="badge" :class="{ settled: completed }">{{ stage }}</span>
      </div>
      <button type="button" :disabled="busy" @click="run(load)">정산 상태 새로고침</button>
    </header>
    <p class="muted">실제 송금은 별도로 진행해 주세요. 의뢰인이 지급 내역을 기록하면 개발자가 실제 받은 금액과 대조해 수령 여부를 확인해요.</p>
    <p v-if="busy" role="status" class="muted">정산 상태를 확인하는 중…</p>
    <p v-if="message" role="status" class="message">{{ message }}</p>
    <p v-if="error" role="alert" class="error">{{ error }}</p>
    <p v-if="row && !fresh && !busy" class="muted">이전 조회 결과예요. 새로고침 후 최신 내역을 확인하세요.</p>
    <dl v-if="row" class="balance">
      <div><dt>계약 총액</dt><dd>{{ won(row.agreedTotalWon) }}</dd></div>
      <div><dt>수령 확인 합계</dt><dd>{{ won(row.receivedTotalWon) }}</dd></div>
      <div><dt>수령 확인 대기</dt><dd>{{ won(row.pendingTotalWon) }}</dd></div>
      <div><dt>수령 미확인 잔액</dt><dd>{{ won(row.remainingWon) }}</dd></div>
    </dl>
    <div v-if="completed" class="fields">
      <h3 ref="completionHeading" tabindex="-1">프로젝트 완료 이력</h3>
      <ProjectCompletionSummary :completion="completed" />
      <FeedbackPanel v-if="!archived || showFeedback" :key="workspaceId" :workspace="workspaceId"
                     :auto-open="showFeedback" :read-only="archived" />
    </div>
    <template v-if="agreement.contract.payments?.length">
      <h3>계약상 지급 일정</h3>
      <ul class="payment-schedule terms">
        <li v-for="item in agreement.contract.payments" :key="item.sequenceNo">
          <span><strong>{{ won(item.amount) }}</strong> · {{ item.conditionText }}</span>
          <span v-if="item.dueDate">약정 지급일 <time :datetime="item.dueDate">{{ item.dueDate }}</time></span>
          <span v-if="dueNotice" class="badge" :data-state="dueNotice.state">{{ dueNotice.text }}</span>
        </li>
      </ul>
    </template>
    <details v-if="open" class="deadline-help">
      <summary>법정 지급기일 확인</summary>
      <p>거래에 적용되는 법정 지급기일은 거래 유형, 지급기일의 시작 기준 및 예외를 확인해 별도로 판단해 주세요.</p>
      <a href="https://www.law.go.kr/lsLinkCommonInfo.do?chrClsCd=010202&amp;lsJoLnkSeq=1033564333" target="_blank" rel="noopener noreferrer">국가법령정보센터 하도급법 제13조</a>
    </details>
    <template v-if="row">
      <p v-if="row.pendingTotalWon > 0" class="muted">수령 확인을 기다리는 금액은 수령 미확인 잔액에 포함돼요.</p>
      <article v-for="payment in row.payments" :key="payment.paymentRecordId"
               :id="'settlement-payment-' + payment.paymentRecordId" class="fields" tabindex="-1">
        <strong>지급 기록 #{{ payment.paymentRecordId }} · {{ won(payment.amountWon) }} · {{ labels[payment.status] }}</strong>
        <p class="preserve">{{ payment.paidOn }} · {{ payment.methodMemo }}</p>
        <a v-if="payment.evidenceUrl && /^https?:\/\//i.test(payment.evidenceUrl)"
           :href="payment.evidenceUrl" target="_blank" rel="noopener noreferrer">지급 증빙 열기</a>
        <p v-if="payment.receiptReason">재확인 사유 {{ payment.receiptReason }}</p>
        <p v-if="payment.supersedesRecordId">기존 지급 기록 #{{ payment.supersedesRecordId }} 보완</p>
      </article>
      <p v-if="mutable && client && pending" class="muted">개발자의 수령 확인을 기다리고 있어요. 응답 후 정산 상태를 새로고침하세요.</p>
      <p v-else-if="mutable && !client && !pending && !completed" class="muted">
        {{ row.status === 'COMPLETE' ? '의뢰인이 프로젝트 완료를 기록하면 종료 이력을 확인할 수 있어요.'
          : row.remainingWon === 0 ? '의뢰인이 정산을 마치면 여기에서 확인할 수 있어요.'
          : '의뢰인이 지급 기록을 남기면 실제 받은 금액과 대조해 주세요.' }}
      </p>
      <form v-if="canPay" class="payment-entry fields" @submit.prevent="pay">
        <h3>외부 지급 기록</h3>
        <p v-if="disputes.length" class="muted">개발자가 재확인을 요청했어요. 아래에서 보완할 기록을 선택하고 실제 지급 내역을 다시 적어 주세요.</p>
        <label v-if="disputes.length">보완할 지급 기록
          <select v-model="replacement" required>
            <option value="">선택</option>
            <option v-for="item in disputes" :key="item.paymentRecordId" :value="item.paymentRecordId">#{{ item.paymentRecordId }} · {{ won(item.amountWon) }}</option>
          </select>
        </label>
        <div class="form-grid">
          <label>지급 금액 (원)<input v-model.number="amount" type="number" required min="1" :max="Math.min(row.remainingWon, 999999999999999)" step="1"></label>
          <label>실제 지급일<input v-model="paidOn" type="date" required min="1000-01-01" :max="today"></label>
        </div>
        <label>지급 설명<textarea v-model="memo" required maxlength="500" rows="2" placeholder="전체 계좌번호나 인증 정보는 입력하지 마세요."></textarea></label>
        <label>지급 증빙 링크 (선택)<input v-model="evidenceUrl" type="url" maxlength="1000" placeholder="https://"></label>
        <button class="primary" type="submit" :disabled="busy || !memo.trim()">외부 지급 기록 저장</button>
      </form>
      <div v-if="mutable && side === 'DEVELOPER' && pending && row.status === 'OPEN'" class="fields">
        <h3>지급 기록 #{{ pending.paymentRecordId }} 수령 확인</h3>
        <label class="inline"><input v-model="receiptAcknowledged" type="checkbox"> {{ won(pending.amountWon) }}을 실제로 수령했어요.</label>
        <button class="primary" type="button" :disabled="busy || !receiptAcknowledged" @click="receipt('CONFIRM')">수령 확인 기록</button>
        <form class="fields" @submit.prevent="receipt('DISPUTE')">
          <p class="muted">받은 금액이 다르거나 입금이 확인되지 않으면 사유를 적어 재확인을 요청하세요.</p>
          <label>재확인 사유<textarea v-model="reason" required maxlength="900" rows="2"></textarea></label>
          <button type="submit" :disabled="busy || !reason.trim()">재확인 요청</button>
        </form>
      </div>
      <div v-if="completeReady" class="fields">
        <p class="muted">개발자가 계약 금액 전액을 받았다고 확인했어요. 정산을 마친 뒤 프로젝트 완료를 따로 기록해 주세요.</p>
        <label class="inline"><input v-model="finishAcknowledged" type="checkbox"> 계약 총액의 수령 확인 기록을 검토했어요.</label>
        <button class="primary" type="button" :disabled="busy || !finishAcknowledged" @click="finish">정산 완료 기록</button>
      </div>
      <div v-if="mutable && client && row.status === 'COMPLETE'" class="fields">
        <label class="inline"><input v-model="endAcknowledged" type="checkbox"> 현재 계약, 검수 결과와 정산 완료 기록을 확인했어요.</label>
        <button class="primary" type="button" :disabled="busy || !endAcknowledged" @click="closeProject">프로젝트 완료 기록</button>
      </div>
    </template>
    <button v-else-if="client && open && basis" class="primary" type="button" :disabled="busy" @click="start">검수 완료 건 정산 시작</button>
    <p v-else-if="fresh && !client && basis">의뢰인이 정산을 시작하면 이곳에서 지급 내역을 확인할 수 있어요.</p>
    <p v-else-if="fresh && !row">검수 합격 기록을 확인한 뒤 정산을 시작할 수 있어요.</p>
  </section>
</template>

<style scoped>
.settlement { margin-top: 20px; padding: clamp(16px, 3vw, 26px); border: 1px solid var(--line); border-radius: 13px; background: var(--paper); overflow-wrap: anywhere; }
.settlement-heading, .settlement-heading div { display: flex; flex-wrap: wrap; align-items: center; gap: 10px; }
.settlement-heading { justify-content: space-between; }
.settlement .settled { color: #196044; background: #e6f3ed; }
.settlement.fields, .settlement .fields { display: grid; gap: 14px; }
.settlement :is(p, h2, h3, ul, dl, dd) { margin: 0; }
.settlement h3 { font-size: 16px; }
.settlement article { padding: 14px 0 0; border-top: 1px solid var(--line); }
.settlement article.fields { gap: 6px; }
.balance { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 10px; }
.balance > div { padding: 16px; background: var(--soft); border-radius: 10px; }
.balance > div:last-child { color: var(--blue-dark); background: var(--blue-light); }
.balance dt { font-size: 14px; }
.balance dd { font-size: clamp(16px,1.5vw,20px); font-weight: 700; font-variant-numeric: tabular-nums; }
.terms { padding-inline-start: 20px; color: var(--reading); white-space: pre-wrap; }
.payment-entry, .completion { padding-top: 18px; border-top: 1px solid var(--line); }
.settlement button { justify-self: start; }
@media (max-width: 940px) { .balance { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
@media (max-width: 540px) {
  .balance { grid-template-columns: minmax(0,1fr); gap: 5px; }
  .balance > div { display: flex; align-items: center; justify-content: space-between; gap: 6px; flex-wrap: wrap; padding: 10px 12px; }
}
.payment-schedule { display: grid; gap: .45rem; padding: 0; list-style: none; }
.payment-schedule li { display: flex; flex-wrap: wrap; align-items: center; gap: .35rem 1rem; }
.deadline-help { font-size: .9rem; }
.deadline-help a { text-decoration: underline; }
</style>

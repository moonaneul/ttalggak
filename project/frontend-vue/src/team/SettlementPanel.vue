<script setup lang="ts">
import DateInput from './DateInput.vue'
import { displayText } from "./display-label"
import WonInput from './WonInput.vue'
import DataNotice from "./DataNotice.vue"
import HelpTip from "./HelpTip.vue"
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
const emit = defineEmits<{ completed: [workspaceId: string] }>()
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
    if (success) message.value = success
  } catch (cause) {
    const code = cause instanceof ApiError ? cause.code : ''
    if (['STALE_REVISION', 'STATE_CONFLICT', 'IDEMPOTENCY_CONFLICT', 'IDEMPOTENCY_EXPIRED'].includes(code)) fresh.value = false
    error.value = ({
      STALE_REVISION: '정산이나 프로젝트 조건이 바뀌었어요. 다시 확인해 주세요.',
      STATE_CONFLICT: '정산 상태가 바뀌었어요. 대금 수령 내역을 다시 확인해 주세요.',
      UNFINISHED_WORK_REQUESTS: '프로젝트를 마치려면 ‘변경 요청’ 탭에서 남은 요청을 처리하거나 취소해 주세요.',
      SUMMARY_TOO_LARGE: '저장할 기록이 너무 커서 프로젝트를 완료하지 못했어요.',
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

function resetPaymentEntry() {
  amount.value = paidOn.value = memo.value = evidenceUrl.value = replacement.value = ''
}

async function load() {
  const previous = row.value
  fresh.value = false
  today.value = seoulDate.format(new Date())
  reason.value = ''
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
  if (previous && (previous.settlementId !== row.value?.settlementId
    || previous.stateEpoch !== row.value.stateEpoch || previous.rowVersion !== row.value.rowVersion)) {
    const hadEntry = amount.value !== '' || paidOn.value || memo.value || evidenceUrl.value || replacement.value
    resetPaymentEntry()
    if (hadEntry) message.value = '정산 내역이 바뀌어 작성 중인 지급 정보를 지웠어요. 수령 확인 합계와 잔액을 확인해 주세요.'
  }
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
    resetPaymentEntry()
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
  }, decision === 'CONFIRM' ? '대금을 받았다고 확인했어요.' : '지급 내역을 다시 확인해 달라고 요청했어요.')
}

function finish() {
  const current = row.value
  if (!current || !completeReady.value || !finishAcknowledged.value) return
  return run(async () => {
    row.value = await completeSettlement(current, commandKey('settlement', current.stateEpoch))
    finishAcknowledged.value = false
  }, '정산을 마쳤어요.')
}

function closeProject() {
  const current = row.value
  if (!current || !mutable.value || !client.value || current.status !== 'COMPLETE' || !endAcknowledged.value) return
  return run(async () => {
    showCompleted(await completeProject(props.workspaceId, current, commandKey('project', current.stateEpoch)))
    endAcknowledged.value = false
    await nextTick()
    completionHeading.value?.focus()
  }, '프로젝트를 마치고 기록을 저장했어요.')
}
</script>

<template>
  <section ref="panel" class="settlement fields" aria-labelledby="settlement-title" tabindex="-1">
    <div class="section-heading">
      <h2 id="settlement-title">{{ completed ? '프로젝트 완료' : '지급과 정산' }}</h2>
      <button type="button" :disabled="busy" @click="run(load)">새로고침</button>
    </div>
    <p v-if="message" class="message" role="status">{{ message }}</p>
    <p v-if="error" class="error" role="alert">{{ error }}</p>
    <div v-if="completed" class="fields">
      <h3 ref="completionHeading" tabindex="-1" class="sr-only">프로젝트 완료 이력</h3>
      <ProjectCompletionSummary :completion="completed" />
      <FeedbackPanel v-if="!archived || showFeedback" :key="workspaceId" :workspace="workspaceId"
                     :auto-open="showFeedback" :read-only="archived" />
    </div>
    <template v-if="agreement.contract.payments?.length">
      <h3 class="schedule-title"><HelpTip label="외부 송금"><template #anchor>지급 일정</template>송금과 계좌 정보 교환은 서비스 밖에서 진행해요. 지급 기록과 증빙에 전체 계좌번호를 남기지 마세요.</HelpTip></h3>
      <ul class="payment-schedule">
        <li v-for="item in agreement.contract.payments" :key="item.sequenceNo">
          <strong>{{ won(item.amount) }}</strong><span>{{ item.conditionText }}</span>
          <span v-if="item.dueDate">약정 지급일 <time :datetime="item.dueDate">{{ item.dueDate }}</time></span>
          <span v-if="dueNotice" class="badge" :data-state="dueNotice.state">{{ dueNotice.text }}</span>
        </li>
      </ul>
    </template>
    <template v-if="row">
      <span v-if="row.status === 'COMPLETE' && !completed" class="badge" data-state="COMPLETE">정산 완료</span>
      <dl v-if="!completed" class="facts payment-totals">
        <div><dt>계약 총액</dt><dd>{{ won(row.agreedTotalWon) }}</dd></div>
        <div><dt>수령 확인액</dt><dd>{{ won(row.receivedTotalWon) }}</dd></div>
        <div><dt>수령 확인 대기</dt><dd>{{ won(row.pendingTotalWon) }}</dd></div>
        <div><dt>미확인 잔액 <HelpTip v-if="row.pendingTotalWon > 0" label="잔액">이미 송금한 금액도 개발자가 수령을 확인할 때까지 잔액에 포함돼요.</HelpTip></dt><dd>{{ won(row.remainingWon) }}</dd></div>
      </dl>

      <article v-for="payment in row.payments" :key="payment.paymentRecordId"
               :id="'settlement-payment-' + payment.paymentRecordId" class="fields payment-row" tabindex="-1">
        <header class="workflow-bar"><strong>{{ won(payment.amountWon) }}</strong>
          <span class="badge" :data-state="payment.status === 'CONFIRMED' ? 'COMPLETE' : payment.status === 'DISPUTED' ? 'CANCELED' : 'PENDING'">{{ labels[payment.status] }}</span>
        </header>
        <dl class="transfer-detail">
          <div><dt>지급일</dt><dd><time :datetime="payment.paidOn">{{ payment.paidOn }}</time></dd></div>
          <div><dt>지급 기록 ID</dt><dd>#{{ payment.paymentRecordId }}</dd></div>
          <div><dt>지급 설명</dt><dd>{{ displayText(payment.methodMemo) }}</dd></div>
        </dl>
        <a v-if="payment.evidenceUrl && /^https?:\/\//i.test(payment.evidenceUrl)"
           :href="payment.evidenceUrl" target="_blank" rel="noopener noreferrer">지급 증빙 열기</a>
        <p v-if="payment.receiptReason" class="dispute"><strong>재확인 사유</strong>{{ payment.receiptReason }}</p>
        <p v-if="payment.supersedesRecordId">기존 지급 기록 #{{ payment.supersedesRecordId }} 보완</p>
      </article>
      <form v-if="canPay" class="fields pay-editor" @submit.prevent="pay">
        <h3><HelpTip label="지급 기록"><template #anchor>{{ disputes.length ? '지급 기록 보완' : '지급 내역 등록' }}</template>이미 송금한 내역을 적어 주세요. 여기서 돈이 이체되지는 않아요.</HelpTip></h3>
        <label v-if="disputes.length">보완할 지급 기록
          <select v-model="replacement" required>
            <option value="">선택</option>
            <option v-for="item in disputes" :key="item.paymentRecordId" :value="item.paymentRecordId">#{{ item.paymentRecordId }} · {{ won(item.amountWon) }}</option>
          </select>
        </label>
        <div class="change-delta"><label>지급 금액 (원)<WonInput v-model="amount" :max="Math.min(row.remainingWon, 999999999999999)" /></label>
        <label>실제 지급일<DateInput aria-label="실제 지급일" v-model="paidOn" type="date" required min="1000-01-01" :max="today" /></label></div>
        <label>지급 설명<textarea v-model="memo" required maxlength="500" rows="2" placeholder="전체 계좌번호나 인증 정보는 입력하지 마세요."></textarea></label>
        <label>지급 증빙 링크 (선택)<input v-model="evidenceUrl" type="url" maxlength="1000" placeholder="https://"></label>
        <button class="primary" type="submit" :disabled="busy || !memo.trim()">지급 내역 저장</button>
      </form>
      <div v-if="mutable && side === 'DEVELOPER' && pending && row.status === 'OPEN'" class="receipt-options">
        <div class="fields"><h3>입금 확인</h3>
        <label class="inline"><input v-model="receiptAcknowledged" type="checkbox"> {{ won(pending.amountWon) }} 입금을 확인했어요.</label>
        <button class="primary" type="button" :disabled="busy || !receiptAcknowledged" @click="receipt('CONFIRM')">수령 확인</button></div>
        <details class="check-again">
          <summary>입금되지 않았거나 금액이 다르면 재확인 요청</summary>
          <form class="fields" @submit.prevent="receipt('DISPUTE')">
          <label>재확인 사유<textarea v-model="reason" required maxlength="900" rows="3" placeholder="입금일 또는 받은 금액이 어떻게 다른지 적어 주세요."></textarea></label>
          <button type="submit" :disabled="busy || !reason.trim()">재확인 요청</button>
          </form>
        </details>
      </div>
      <div v-if="completeReady" class="fields">
        <label class="inline"><input v-model="finishAcknowledged" type="checkbox"> 계약 총액의 수령 확인 기록을 검토했어요.</label>
        <button type="button" :disabled="busy || !finishAcknowledged" @click="finish">정산 완료 기록</button>
      </div>
      <div v-if="mutable && client && row.status === 'COMPLETE'" class="fields">
        <label class="inline"><input v-model="endAcknowledged" type="checkbox"> 현재 계약, 검수 결과와 정산 완료 기록을 확인했어요.</label>
        <button class="primary" type="button" :disabled="busy || !endAcknowledged" @click="closeProject">프로젝트 완료 기록</button>
      </div>
    </template>
    <button v-else-if="client && open && basis" type="button" :disabled="busy" @click="start">정산 시작하기</button>
    <p v-else-if="fresh && !row" class="message">검수 통과 후 정산 가능</p>
    <DataNotice title="지급 기한 관련 법령" v-if="open" class="deadline-help">
      <p>거래에 적용되는 법정 지급기일은 거래 유형, 지급기일의 시작 기준 및 예외를 확인해 별도로 판단해 주세요.</p>
      <a href="https://www.law.go.kr/lsLinkCommonInfo.do?chrClsCd=010202&amp;lsJoLnkSeq=1033564333" target="_blank" rel="noopener noreferrer">국가법령정보센터 하도급법 제13조</a>
    </DataNotice>
  </section>
</template>

<style scoped>
.settlement { margin-top: 1rem; padding: clamp(1rem, 3vw, 1.6rem); border: 1px solid var(--border); border-radius: 1rem; background: var(--paper); overflow-wrap: anywhere; }
.fields, label { display: grid; gap: .65rem; }
.inline { display: flex; align-items: center; gap: .45rem; }
input:not([type=checkbox]), textarea, select { width: 100%; font: inherit; padding: .5rem; border-radius: .4rem; border: 1px solid var(--border); }
.payment-schedule { display: grid; gap: .45rem; padding: 0; list-style: none; }
.payment-schedule li { display: flex; flex-wrap: wrap; align-items: center; gap: .35rem 1rem; }
.deadline-help { font-size: .9rem; }
.deadline-help a { text-decoration: underline; }
button { justify-self: start; border: 0; border-radius: .45rem; padding: .6rem .85rem; background: var(--blue); color: white; }
button:disabled { opacity: .55; }
p, h2, h3, ul { margin: 0; }
article { padding: .65rem 0; border-top: 1px solid var(--border); }
.team-app .settlement { gap:22px; margin:0; }
.team-app .settlement button { justify-self:end; }
.settlement .payment-schedule li { padding:18px; gap:10px 16px; background:var(--soft); border-radius:12px; line-height:1.6; }
.payment-schedule li > strong,.payment-row header strong { font-size:20px; }
.payment-schedule span:has(time),.paid-info small { margin-left:auto; font-size:14px; color:var(--muted); }
.payment-row { padding:20px 0; }
.paid-info { display:flex; flex-wrap:wrap; align-items:center; gap:12px; }
.dispute { display:grid; gap:6px; background:#fff4e8; color:#86440b; padding:14px 18px; border-radius:10px; }
.team-app .settlement :is(.receipt-options > *, .pay-editor) { gap:16px; align-content:start; padding:22px; border:1px solid var(--border); border-radius:14px; }
.receipt-options { display:grid; gap:14px; grid-template-columns:repeat(auto-fit,minmax(min(100%,280px),1fr)); }
.team-app .settlement .receipt-options > div { align-content:space-between; }
.team-app .settlement .facts { grid-template-columns:repeat(2,minmax(0,1fr)); gap:18px; }
@media(max-width:570px){.team-app .settlement .facts { grid-template-columns:1fr; } .payment-schedule span:has(time) { width:100%; } }

.team-app .settlement .schedule-title { margin-bottom:-9px; }
.team-app .settlement .payment-schedule li { display:grid; grid-template-columns:minmax(0,1fr) auto; align-items:center; padding:18px 20px; gap:6px 16px; }
.payment-schedule li > span:nth-child(2) { grid-column:1; color:var(--muted); font-size:14px; }
.payment-schedule li span:has(time) { grid-area:1/2; margin:0; }
.payment-schedule li > .badge { justify-self:end; }
.team-app .settlement .payment-row { gap:14px; margin:0; padding:22px 0 4px; }
.team-app .settlement .paid-info { gap:10px 18px; line-height:1.6; }
.team-app .settlement .receipt-options { gap:24px; }
.team-app .settlement .receipt-options > :is(div,form) { padding:18px 0; border:0; border-radius:0; border-top:2px solid #cbd2dc; gap:18px; line-height:1.65; }
.team-app .settlement .receipt-options > div { border-color:#56a48a; }
.team-app .settlement .dispute { gap:10px; line-height:1.7; white-space:pre-wrap; }
.team-app .settlement .pay-editor { padding:24px 0 0; gap:20px; border-radius:0; border:0; border-top:1px solid var(--border); }
.team-app .settlement .pay-editor label { gap:10px; }
.team-app .settlement :deep(.deadline-help) { justify-self:start; color:var(--muted); font-size:13px; }
@media(max-width:650px){ .team-app .settlement .payment-schedule li { grid-template-columns:1fr; } .payment-schedule li span:has(time) {grid-area:auto;} .payment-schedule li > .badge {justify-self:start;} }
.team-app .settlement .payment-row { gap:18px; padding:24px 0 8px; }
.payment-row header strong { font-size:23px; }
.transfer-detail dt { color:var(--muted); font-size:14px; }
.transfer-detail dd { margin:6px 0 0; font-size:16px; overflow-wrap:anywhere; line-height:1.6; }
.team-app .settlement .receipt-options { grid-template-columns:1fr; gap:12px; }
.team-app .settlement .receipt-options > div { background:#f1f7f5; border:0; border-radius:12px; padding:20px; display:grid; grid-template-columns:1fr auto; align-items:center; gap:10px 16px; }
.receipt-options > div h3 { grid-column:1/-1; margin:0; font-size:18px; }
.receipt-options .check-again { padding:10px 0; border:0; }
.receipt-options summary { cursor:pointer; font-weight:600; line-height:1.6; }
.receipt-options form { margin-top:16px; gap:14px; }
.receipt-options form button { justify-self:end; }
.team-app .settlement .dispute { margin:0; }
@media(max-width:640px){.team-app .settlement .receipt-options > div { grid-template-columns:1fr; }}
.team-app .settlement .facts.payment-totals { display:grid; grid-template-columns:repeat(auto-fit,minmax(min(100%,185px),1fr)); gap:12px; padding:0; margin:8px 0; background:none; }
.team-app .settlement .payment-totals > div { display:grid; gap:10px; align-content:space-between; padding:18px; background:#f4f6f9; border-radius:12px; min-width:0; }
.team-app .settlement .payment-totals dt { font-size:14px; color:#49586b; }
.team-app .settlement .payment-totals dd { font-size:clamp(18px,1.6vw,23px); font-variant-numeric:tabular-nums; letter-spacing:-.03em; margin:0; overflow-wrap:anywhere; }
.team-app .settlement .payment-totals > div:last-child { background:#eaf2fc; color:#184780; }
.team-app .settlement .payment-row { padding:clamp(16px,2vw,24px); background:white; border:1px solid var(--border); border-radius:14px; gap:18px; }
.team-app .settlement .transfer-detail { display:grid; gap:12px; margin:0; padding-top:16px; border-top:1px solid var(--border); }
.transfer-detail div { display:grid; grid-template-columns:100px minmax(0,1fr); align-items:baseline; gap:12px; }
.transfer-detail div dd { margin:0; white-space:pre-wrap; }
.team-app .settlement .payment-row .dispute { display:grid; gap:6px; padding:16px; border-radius:10px; background:#fff4ea; color:#823c16; overflow-wrap:anywhere; }
.team-app .settlement .receipt-options .check-again { padding:16px 20px; background:var(--soft); border-radius:12px; }
.team-app .settlement .pay-editor .change-delta { display:grid; grid-template-columns:repeat(auto-fit,minmax(min(100%,220px),1fr)); align-items:start; gap:18px; }
.team-app .settlement .pay-editor label { min-width:0; }
.team-app .settlement .pay-editor button { justify-self:end; }
</style>

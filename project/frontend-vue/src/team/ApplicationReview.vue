<script setup lang="ts">
import { scopeOnly } from "./application-review"
import { displayName, displayText } from "./display-label"
import WonInput from './WonInput.vue'
import { History, Undo2 } from 'lucide-vue-next'
import { computed, nextTick, ref } from 'vue'
import { applicationLabels, applicationState, answerLabels, type Application, type Thread } from './recruitment'
import { scheduleSummary } from './application-review'
import type { pendingScope } from './application-review'

const props = defineProps<{
  targetDate?: string | null; application: Application; nickname?: string | null; owner: boolean
  offered: boolean; canWithdraw: boolean; canAsk: boolean; canWrite: boolean
  unresolved: ReturnType<typeof pendingScope>; questions: Thread[]
  money: (value: number) => string; title: (id: string) => string
}>()
const emit = defineEmits<{
  withdraw: []; cancel: [thread: Thread]; ask: []; answer: [thread: Thread]; refresh: []
}>()
const question = defineModel<string>('question', { required: true })
const itemId = defineModel<string>('itemId', { required: true })
const reply = defineModel<{ threadId: string; answer: string; proposedTerm: string; additionalAmountWon: number; additionalDays: number }>('reply', { required: true })
const status = computed(() => props.offered ? 'OFFERED' : applicationState(props.application))
const heading = ref<HTMLElement>()
const questionText = ref<HTMLTextAreaElement>()
const needs = computed(() => new Map(props.unresolved.map(row => [row.itemId, row])))
const awaitingReply = computed(() => props.unresolved.some(row => row.waiting))
const schedule = computed(() => scheduleSummary(props.application.availableStartDate ?? '', props.application.durationDays, props.targetDate ?? null))
const beforeSelection = computed(() => props.canAsk && !props.offered && props.application.status === 'SUBMITTED')
const orderedAnswers = computed(() => beforeSelection.value
  ? [...props.application.answers].sort((a,b) => Number(needs.value.has(b.itemId)) - Number(needs.value.has(a.itemId)))
  : props.application.answers)
const drafts = new Map<string, string>()
async function compose(id: string, text?: string) {
  if (!props.canAsk) return
  if (itemId.value) drafts.set(itemId.value, question.value)
  question.value = text ?? drafts.get(id) ?? ''
  drafts.delete(id)
  itemId.value = id
  await nextTick()
  questionText.value?.focus()
}
defineExpose({ focus: () => heading.value?.focus(), compose })
</script>

<template>
  <header class="review-line">
    <div>
      <h2 ref="heading" tabindex="-1">{{ displayName(owner ? (nickname || '개발자 #' + application.applicantId) + '님의 지원서' : '내 지원서') }}</h2>
      <span class="badge" :data-state="status">{{ applicationLabels[status] ?? status }}</span>
      <p v-if="owner && application.profileSnapshot?.headline" class="muted">{{ application.profileSnapshot.headline }}</p>
    </div>
    <RouterLink v-if="owner" :to="{ name: 'developer-portfolio', params: { memberId: application.applicantId }, query: { application: application.applicationId } }" class="button-link">지원자 프로필</RouterLink>
    <div v-if="!owner && (!offered || canWithdraw)" class="review-links">
      <RouterLink v-if="!offered" :to="{ name: 'application-history', params: { applicationId: application.applicationId } }" class="button-link history-link">
        <History :size="16" aria-hidden="true" /> 제출 이력
      </RouterLink>
      <button v-if="canWithdraw" type="button" class="danger-outline" @click="emit('withdraw')">
        <Undo2 :size="16" aria-hidden="true" /> 지원 철회
      </button>
    </div>
  </header>
  <dl class="facts">
    <div><dt>제안 금액</dt><dd>{{ money(application.quoteAmountWon) }}</dd></div>
    <div><dt>작업 기간</dt><dd>{{ application.durationDays }}일</dd></div>
    <div><dt>착수 가능일</dt><dd>{{ application.availableStartDate ?? '협의' }}</dd></div>
  </dl>
  <p v-if="schedule" role="status">예상 완료일 {{ schedule.completionDate }}<template v-if="schedule.slackDays !== null"> · {{ schedule.overdue ? '희망 완료일보다 ' + Math.abs(schedule.slackDays) + '일 늦음' : '희망 완료일까지 ' + schedule.slackDays + '일 여유' }}</template></p>
  <dl class="plan">
    <div><dt>작업 계획</dt><dd class="preserve">{{ application.workPlan }}</dd></div>
    <div><dt>추가 비용</dt><dd class="preserve">{{ application.additionalCosts || '없음' }}</dd></div>
  </dl>
  <section v-if="application.answers.length" class="proposal">
    <h3>요구사항별 제안</h3>
    <div v-if="beforeSelection && unresolved.length" class="review-line blocker" role="status">
      <div>
        <strong>선정 전 확인 {{ unresolved.length }}건</strong>
        <p>{{ awaitingReply ? '지원자 답변 대기 중' : '선정하려면 표시된 항목에 답변이 필요해요.' }}</p>
      </div>
      <button v-if="awaitingReply && !itemId" type="button" @click="emit('refresh')">답변 새로고침</button>
    </div>
    <div v-for="a in orderedAnswers" :key="a.itemId" class="proposal-row" :class="{ pending: beforeSelection && needs.has(a.itemId) }">
      <div>
        <strong>{{ displayText(title(a.itemId)) }}</strong>
        <span class="badge" :data-state="a.state">{{ answerLabels[a.state] }}</span>
        <p v-if="a.text && !scopeOnly(a)" class="preserve">{{ a.text }}</p>
      </div>
      <span v-if="needs.get(a.itemId)?.waiting" class="badge" data-state="PENDING">{{ owner ? '답변 대기 중' : '답변 필요' }}</span>
      <button v-else-if="canAsk && itemId !== a.itemId" type="button" :class="{ primary: beforeSelection && needs.has(a.itemId) }"
        :aria-label="title(a.itemId) + ' 항목 질문하기'" @click="compose(a.itemId)">
        {{ drafts.get(a.itemId) ? '이어서 작성' : beforeSelection && needs.has(a.itemId) ? '선정 전 질문하기' : '질문하기' }}
      </button>
    </div>
  </section>
  <form v-if="canAsk && itemId" class="question-form" @submit.prevent="emit('ask')">
    <h3>지원자에게 질문하기</h3>
    <p class="question-topic">관련 작업 <strong>{{ displayText(title(itemId)) }}</strong></p>
    <label>확인할 내용
      <textarea ref="questionText" v-model.trim="question" required maxlength="4000" rows="3" placeholder="어디까지 작업하는지, 추가 비용이 드는지 물어보세요."></textarea>
    </label>
    <div class="actions">
      <button type="button" @click="itemId = question = ''">취소</button>
      <button class="primary" :disabled="!question">질문 보내기</button>
    </div>
  </form>
  <slot />
  <h3 v-if="questions.length">질문과 답변</h3>
  <article v-for="t in questions" :key="t.threadId" class="clarification">
    <header class="section-heading">
      <strong>{{ t.basisCurrent ? '' : '이전 내용 · ' }}{{ displayText(title(t.itemId)) }}</strong>
      <span class="badge" :data-state="t.status === 'OPEN' ? 'PENDING' : t.status">{{ t.status === 'CANCELED' ? '취소됨' : t.latestReply ? '답변 완료' : '답변 대기' }}</span>
    </header>
    <p class="preserve">{{ t.question }}</p>
    <button v-if="owner && canWrite && t.basisCurrent && t.status === 'OPEN'" class="danger-outline question-cancel"
      type="button" @click="emit('cancel', t)">질문 취소</button>
    <div v-if="t.latestReply" class="response">
      <p class="preserve"><strong>답변</strong> {{ t.latestReply.answer }}</p>
      <p class="preserve"><strong>제안 조건</strong> {{ t.latestReply.proposedTerm }}</p>
      <p class="muted">추가 금액 {{ money(t.latestReply.additionalAmountWon) }} · 추가 기간 {{ t.latestReply.additionalDays }}일</p>
    </div>
    <template v-if="!owner && t.basisCurrent && !t.latestReply && t.status !== 'CANCELED'">
      <button v-if="reply.threadId !== t.threadId" class="button" @click="reply = { threadId: t.threadId, answer: '', proposedTerm: '', additionalAmountWon: 0, additionalDays: 0 }">답변 작성</button>
      <form v-else @submit.prevent="emit('answer', t)">
        <label>답변<textarea v-model="reply.answer" required maxlength="4000"></textarea></label>
        <label>계약에 제안할 조건<textarea v-model="reply.proposedTerm" required maxlength="4000"></textarea></label>
        <label>추가 금액 (원)<WonInput v-model="reply.additionalAmountWon" :min="0" /></label>
        <label>추가 기간 (일)<input v-model.number="reply.additionalDays" type="number" min="0" required></label>
        <button class="button">답변 제출</button>
      </form>
    </template>
  </article>
</template>

<style scoped>
.review-line, .review-links, .proposal-row { display: flex; align-items: center; flex-wrap: wrap; gap: 10px 16px; justify-content: space-between; }
.review-links { justify-content: flex-start; font-size: 14px; }
.review-links :deep(button) { padding: 4px 8px; min-height: 32px; }
.plan { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(240px, 100%), 1fr)); gap: 16px; margin: 0; }
.plan dt { font-weight: 700; }
.plan dd, .proposal-row p, .review-line p { margin: 5px 0 0; line-height: 1.55; }
.proposal { display: grid; gap: 10px; }
.proposal-row { border-top: 1px solid var(--border); padding-top: 10px; }
.proposal-row > div, .review-line > div { flex: 1 1 240px; min-width: 0; }
.proposal-row .badge { margin-left: 8px; }
.proposal-row button { font-size: 13px; min-height: 36px; }
.clarification, .question-form, .clarification form { display: grid; gap: 10px; min-width: 0; }
.clarification, .question-form, .blocker { padding: 14px 16px; border-radius: 10px; background: var(--soft); }
.clarification button { justify-self: start; }
.response { display: grid; gap: 6px; border-left: 3px solid var(--green-line); padding-left: 12px; }
.blocker { color: var(--yellow-text); background: var(--yellow-soft); font-size: 14px; }
.proposal { gap:16px; }
.proposal .proposal-row { padding:16px; border:1px solid var(--border); border-radius:12px; }
.proposal .proposal-row:has([data-state=PENDING]) { border-color:var(--yellow-line); }
.plan > div { background:var(--soft); padding:16px; border-radius:12px; }
.plan dt { color:var(--muted); font-size:14px; }
.question-form { border-left:3px solid var(--ink); gap:14px; }
.review-line > .button-link { margin-left:auto; }
.proposal-row.pending { background:#fffbf0; padding:16px; border-radius:10px; margin:10px 0; }
.proposal-row > div { flex:1 1 230px; }
.proposal-row strong { margin-right:10px; }

.team-app header.review-line h2 { display:inline; margin-right:10px; vertical-align:middle; }
.team-app header.review-line .badge { vertical-align:middle; }
.team-app .proposal .proposal-row { padding:18px 0; border:0; border-top:1px solid var(--border); border-radius:0; }
.team-app .proposal .proposal-row.pending { padding:16px; border:1px solid #f2cd82; margin:0; border-radius:10px; }
.team-app .review-links .danger-outline { color:var(--red-text); background:var(--paper); border-color:var(--red-line); }
.team-app .review-links .danger-outline:hover { background:#fff0ef; }
.team-app header.review-line { align-items:center; gap:14px; margin:0; }
header.review-line > div { display:flex; align-items:center; flex-wrap:wrap; gap:8px 12px; }
header.review-line h2 { margin:0; font-size:24px; }
header.review-line p { flex-basis:100%; margin:0; }
.team-app dl.facts { gap:20px; padding:20px; margin:0; background:var(--soft); border-radius:12px; }
.team-app dl.plan { margin-block:24px; display:grid; gap:18px; line-height:1.7; }
.plan dd { margin:4px 0 0; }
.team-app section.proposal { margin-top:28px; }
.team-app section.proposal h3 { font-size:19px; margin:0 0 16px; }
.team-app .proposal-row { padding:20px 0; gap:16px; align-items:flex-start; line-height:1.65; }
.proposal-row > div { flex:1 1 220px; }
.team-app .proposal-row .preserve { margin:9px 0 0; font-size:15px; }
.team-app form.question-form { display:grid; gap:16px; padding:22px; margin-top:20px; background:#f4f7fb; border-radius:14px; border:0; }
.question-form h3 { margin:0; font-size:19px; }
.question-topic { color:var(--muted); margin:0; font-size:14px; }
.question-topic strong { color:var(--ink); padding-left:8px; }
.question-form label { display:grid; gap:8px; }
.question-form textarea { min-height:112px; line-height:1.65; background:white; }
.question-form .actions { justify-content:flex-end; }
.team-app header.review-line .review-links { flex:0 1 auto; margin:0 0 0 auto; gap:8px; justify-content:flex-end; }
.team-app .review-links :is(.history-link, .danger-outline) {
  display:inline-flex; align-items:center; justify-content:center; gap:6px; border-radius:9px;
  min-height:40px; padding:8px 13px; font-size:14px; font-weight:600; text-decoration:none;
}
.team-app .review-links .history-link { color:var(--ink); background:var(--soft); border:1px solid var(--border); }
.team-app .review-links .history-link:hover { background:var(--selected); }
@media (max-width:540px) {
  .team-app header.review-line .review-links { flex-basis:100%; justify-content:flex-start; }
  .team-app .review-links > * { flex:1; }
}
</style>

<script setup lang="ts">
import DateInput from './DateInput.vue'
import { displayText } from "./display-label"
import WonInput from './WonInput.vue'
import HelpTip from "./HelpTip.vue"
import { computed, ref, watch } from 'vue'
import { scopeChoice, daysToTarget, noExtraCosts, scheduleSummary } from './application-review'
import type { Answer, ApplicationDraft, Posting } from './recruitment'

const props = defineProps<{ posting: Posting; requiresConfirmation?: boolean; reconfirming?: boolean }>()
const form = defineModel<ApplicationDraft>({ required: true })
const answers = defineModel<Answer[]>('answers', { required: true })
const confirmed = defineModel<boolean>('confirmed', { default: false })
const emit = defineEmits<{ submit: []; close: [] }>()
const schedule = computed(() => scheduleSummary(form.value.availableStartDate, form.value.durationDays, props.posting.desiredCompletionDate))
function submit() { if (!schedule.value?.overdue) emit('submit') }
const suggested = computed(() => daysToTarget(form.value.availableStartDate, props.posting.desiredCompletionDate))
const autoDuration = ref(!props.requiresConfirmation && !form.value.durationDays)
const previousCosts = ref('')
const costsCovered = ref(false)
const initialNotes = ref(new Set<string>())
watch(() => answers.value, rows => {
  initialNotes.value = new Set(rows.filter(row => row.text).map(row => row.itemId))
}, { immediate: true })
watch(() => form.value, current => {
  previousCosts.value = ''
  costsCovered.value = current.additionalCosts === noExtraCosts
}, { immediate: true })
function toggleCosts(event: Event) {
  costsCovered.value = (event.target as HTMLInputElement).checked
  if (costsCovered.value) {
    previousCosts.value = form.value.additionalCosts
    form.value.additionalCosts = noExtraCosts
  } else {
    form.value.additionalCosts = previousCosts.value
  }
}
watch(suggested, days => {
  if (autoDuration.value) form.value.durationDays = days
})
function matchTarget() {
  autoDuration.value = true
  form.value.durationDays = suggested.value
}
</script>

<template>
  <form class="panel application-form fields" @submit.prevent="submit">
    <h2><HelpTip label="지원서 공개 범위"><template #anchor>{{ reconfirming ? '최신 공고에 맞춰 지원서 작성' : requiresConfirmation ? '지원서 수정' : '지원서 작성' }}</template>지원하면 의뢰인이 내 프로필과 지원서를 볼 수 있어요.</HelpTip></h2>
    <fieldset class="application-terms">
      <legend><HelpTip label="견적과 일정"><template #anchor>견적과 일정</template>공고에 예산이 있으면 첫 견적에 자동으로 채워요. 희망 완료일이 있으면 착수일부터 작업 기간을 계산할 수 있어요.</HelpTip></legend>
      <label>견적 (원)<WonInput v-model="form.quoteAmountWon" /></label>
      <label>착수 가능일 (선택)<DateInput aria-label="착수 가능일 (선택)" v-model="form.availableStartDate" type="date" /></label>
      <label>작업 기간 (일)<input v-model.number="form.durationDays" required type="number" min="1" placeholder="예상 소요일" @input="autoDuration = false"></label>
      <div v-if="posting.desiredCompletionDate && form.availableStartDate && (!suggested || form.durationDays !== suggested)" class="terms-note muted" aria-live="polite">
        <template v-if="!suggested">기간을 계산할 수 없어요. 직접 입력하세요.</template>
        <button v-else type="button" @click="matchTarget">희망 완료일에 맞추기 · {{ suggested }}일</button>
      </div>
      <p v-if="schedule" class="terms-note" :class="{ error: schedule.overdue }" role="status">
        예상 완료일 {{ schedule.completionDate }}
        <template v-if="schedule.slackDays !== null"> · {{ schedule.overdue ? '희망 완료일보다 ' + Math.abs(schedule.slackDays) + '일 늦어요. 착수일이나 작업 기간을 조정해 주세요.' : schedule.slackDays === 0 ? '희망 완료일에 완료해요. 여유 0일' : '희망 완료일까지 ' + schedule.slackDays + '일 여유' }}</template>
      </p>
    </fieldset>

    <fieldset v-if="answers.length" class="application-scope">
      <legend>작업 범위</legend>
      <div class="scope-grid">
        <p class="scope-help">견적에 포함할 항목을 선택하세요. 공고와 같은 내용은 다시 적지 않아도 돼요. 협의할 항목은 선정 전에 의뢰인과 확인해요.</p>
        <section v-for="(row, index) in answers" :key="row.itemId" class="scope-item">
          <header><h3>{{ displayText(posting.items[index]?.title) }}</h3>
            <p v-if="posting.items[index]?.text">{{ posting.items[index]?.text }}</p>
          </header>
          <label class="scope-choice">
            <select v-model="row.state" :aria-label="posting.items[index]?.title + ' 작업 범위'" :disabled="posting.items[index]?.state === 'EXCLUDED'">
              <option value="INCLUDED">{{ row.text.trim() ? '포함' : scopeChoice }}</option>
              <option value="EXCLUDED">제외</option>
              <option value="DISCUSS">협의</option>
              <option v-if="row.state === 'UNANSWERED'" value="UNANSWERED">미답변</option>
            </select>
          </label>
          <div v-if="row.state !== 'UNANSWERED'" class="scope-comment">
            <details :open="initialNotes.has(row.itemId)">
              <summary>{{ row.state === 'INCLUDED' ? '구현 범위 설명' : row.state === 'DISCUSS' ? '협의할 내용' : '제외 사유' }} (선택)</summary>
              <textarea v-model="row.text" :aria-label="posting.items[index]?.title + ' 추가 설명'" maxlength="2000" rows="2"
                :placeholder="row.state === 'INCLUDED' ? '예) 상품 공개 예약은 분 단위로 설정할 수 있어요.' : '의뢰인과 확인할 조건이 있으면 적어 주세요.'"></textarea>
            </details>
          </div>
        </section>
      </div>
    </fieldset>

    <fieldset class="work-plan"><legend>진행 계획과 비용</legend>
    <div class="form-grid">
      <label>작업 계획<textarea v-model.trim="form.workPlan" required maxlength="4000" rows="3"
        placeholder="예) 첫 주에 화면 시안을 공유하고, 기능 구현 후 테스트 주소를 보내드려요."></textarea></label>
      <div class="cost-choice">
        <label class="check"><input type="checkbox" :checked="costsCovered" @change="toggleCosts">추가 비용 없음</label>
        <label v-if="!costsCovered">추가 비용 조건<textarea v-model.trim="form.additionalCosts" required maxlength="4000" rows="3"
          placeholder="예) 도메인 구입비는 의뢰인이 별도로 부담해요."></textarea></label>
      </div>
    </div>
    </fieldset>
    <label v-if="requiresConfirmation" class="check">
      <input v-model="confirmed" type="checkbox" required> 최신 공고의 조건과 작성한 제안을 확인했습니다.
    </label>
    <footer class="application-footer">
      <div class="application-actions">
        <button type="button" @click="$emit('close')">공고로 돌아가기</button>
        <button class="primary" type="submit" :disabled="(requiresConfirmation && !confirmed) || schedule?.overdue">
          {{ reconfirming ? '다시 제출' : requiresConfirmation ? '수정 내용 제출' : '지원서 제출' }}
        </button>
      </div>
    </footer>
  </form>
</template>

<style scoped>
.terms-note { grid-column: 1 / -1; line-height: 1.6; font-size: 14px; }
.application-form { margin: 0; }
.application-form fieldset { min-width: 0; margin: 0; }
.application-terms, .application-scope { padding: 0; border: 0; }
.application-terms { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 180px), 1fr)); gap: 12px; }
.application-terms > legend, .application-scope > legend { margin-bottom: 10px; font-weight: 700; }
.scope-grid { display:grid; gap:0; }
.scope-item { display:grid; gap:10px 24px; grid-template-columns:minmax(0,1fr) auto; padding:20px 0; border-top:1px solid var(--border); }
.scope-item h3 { font-size:17px; }
.scope-item p { font-weight:400; font-size:14px; color:var(--muted); margin:8px 0 0; }
.scope-item .scope-comment { grid-column:1/-1; }
@media(max-width:600px){.scope-item {grid-template-columns:1fr;}}
.scope-item legend { padding: 0 4px; font-size: 14px; font-weight: 650; }
.application-footer, .application-actions { display: flex; align-items: center; flex-wrap: wrap; gap: 10px; }
.application-footer { justify-content: space-between; }
.team-app .scope-item h3 { font-size:18px; letter-spacing:-.02em; margin:0; }
.scope-item header p { line-height:1.65; color:#536074; word-break:keep-all; }
.team-app .scope-item label { font-size:14px; font-weight:600; color:#4a5563; }
.team-app .scope-item :is(textarea,select) { font-size:16px; color:var(--ink); line-height:1.6; font-weight:450; }
.team-app .scope-item { align-items:center; }
.team-app .application-form > fieldset > legend { font-size:19px; }
.team-app form.application-form { gap:32px; }
.team-app form.application-form > h2 { font-size:clamp(23px,3vw,28px); line-height:1.35; margin:0; }
.team-app form.application-form > fieldset { min-width:0; padding:0; border:0; margin:0; }
.team-app form.application-form > fieldset > legend { float:left; width:100%; font-size:19px; font-weight:700; padding:0 0 14px; margin:0; border-bottom:1px solid var(--border); grid-column:1/-1; }
.work-plan .form-grid { clear:both; padding-top:18px; gap:18px; }
.application-form .scope-grid { clear:both; }
.scope-help { margin:14px 0; color:var(--muted); font-size:14px; line-height:1.65; }
.team-app .application-form .scope-item h3 { font-size:16px; }
.scope-comment { display:flex; flex-wrap:wrap; gap:6px 14px; align-items:baseline; font-size:14px; }
.scope-comment details[open] { flex-basis:100%; }
.scope-comment summary { cursor:pointer; color:#24559a; font-weight:600; }
.scope-comment textarea { margin-top:8px; width:100%; }
.cost-choice { display:grid; gap:10px; align-content:start; }
.team-app .application-form .application-actions { margin-left:auto; }
.team-app .application-form .application-terms { gap:18px; }
@media (min-width:800px) {
  .team-app .application-form .application-terms { grid-template-columns:repeat(3,minmax(0,1fr)); }
}
.application-form textarea { line-height:1.65; }
.team-app .scope-item .scope-choice { display:flex; align-items:center; gap:16px; }
.team-app .scope-choice select { width:9rem; }
</style>

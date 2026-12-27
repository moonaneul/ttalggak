<script setup lang="ts">
import type { Answer, ApplicationDraft, Posting } from './recruitment'

defineProps<{ items: Posting['items']; requiresConfirmation?: boolean; reconfirming?: boolean }>()
const form = defineModel<ApplicationDraft>({ required: true })
const answers = defineModel<Answer[]>('answers', { required: true })
const confirmed = defineModel<boolean>('confirmed', { default: false })
defineEmits<{ submit: []; close: [] }>()
</script>

<template>
  <form class="panel application-form fields" @submit.prevent="$emit('submit')">
    <h2>{{ reconfirming ? '최신 공고에 맞춰 지원서 작성' : requiresConfirmation ? '지원서 수정' : '지원서 작성' }}</h2>
    <fieldset class="application-terms">
      <legend>견적과 일정</legend>
      <label>견적 (원)<input v-model.number="form.quoteAmountWon" required type="number" min="1" max="999999999999999"></label>
      <label>작업 기간 (일)<input v-model.number="form.durationDays" required type="number" min="1"></label>
      <label>착수 가능일 (선택)<input v-model="form.availableStartDate" type="date"></label>
    </fieldset>

    <fieldset v-if="answers.length" class="application-scope">
      <legend>요구사항별 제안</legend>
      <p class="muted">견적에 들어가는 작업은 ‘포함’, 조건을 더 정해야 할 작업은 ‘협의’, 맡지 않을 작업은 ‘제외’를 선택하세요.</p>
      <div class="scope-grid">
        <fieldset v-for="(row, index) in answers" :key="row.itemId" class="scope-item">
          <legend>{{ items[index]?.title }}</legend>
          <p v-if="items[index]?.text" class="scope-source">{{ items[index]?.text }}</p>
          <small v-if="items[index]?.state === 'EXCLUDED'">의뢰인이 제외한 항목이에요.</small>
          <label>작업 범위
            <select v-model="row.state" :disabled="items[index]?.state === 'EXCLUDED'">
              <option value="INCLUDED">포함</option>
              <option value="EXCLUDED">제외</option>
              <option value="DISCUSS">협의</option>
              <option v-if="row.state === 'UNANSWERED'" value="UNANSWERED">미답변</option>
            </select>
          </label>
          <label>구현 내용 또는 협의 사항
            <textarea v-model="row.text" :disabled="row.state === 'UNANSWERED'" :required="row.state === 'INCLUDED'" maxlength="2000" rows="2"></textarea>
          </label>
        </fieldset>
      </div>
    </fieldset>

    <div class="form-grid">
      <label>작업 계획<textarea v-model.trim="form.workPlan" required maxlength="4000" rows="3"></textarea></label>
      <label>추가 비용 조건<textarea v-model.trim="form.additionalCosts" placeholder="어떤 경우에 비용이 더 드는지 적어 주세요. 추가 비용이 없다면 ‘없음’으로 적어 주세요." required maxlength="4000" rows="3"></textarea></label>
    </div>
    <label v-if="requiresConfirmation" class="check">
      <input v-model="confirmed" type="checkbox" required> 최신 공고의 조건과 작성한 제안을 확인했습니다.
    </label>
    <footer class="application-footer">
      <div>
        <strong v-if="answers.length">포함 {{ answers.filter(a => a.state === 'INCLUDED').length }} · 협의 {{ answers.filter(a => a.state === 'DISCUSS').length }} · 제외 {{ answers.filter(a => a.state === 'EXCLUDED').length }}</strong>
        <p class="muted">제출하면 개발자 프로필과 지원서가 의뢰인에게 전달돼요.</p>
      </div>
      <div class="application-actions">
        <button type="button" @click="$emit('close')">접기</button>
        <button class="primary" type="submit" :disabled="requiresConfirmation && !confirmed">
          {{ reconfirming ? '다시 제출' : requiresConfirmation ? '수정 내용 제출' : '지원서 제출' }}
        </button>
      </div>
    </footer>
  </form>
</template>

<style scoped>
.application-form { margin: 0; }
.application-form fieldset { min-width: 0; margin: 0; }
.application-terms, .application-scope { padding: 0; border: 0; }
.application-terms { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 180px), 1fr)); gap: 12px; }
.application-terms > legend, .application-scope > legend { margin-bottom: 10px; font-weight: 700; }
.scope-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 270px), 1fr)); gap: 10px; }
.scope-item { display: grid; align-content: start; gap: 10px; padding: 8px 12px 12px; border: 1px solid var(--border); border-radius: 10px; }
.scope-item legend { padding: 0 4px; font-size: 14px; font-weight: 650; }
.application-footer, .application-actions { display: flex; align-items: center; flex-wrap: wrap; gap: 10px; }
.application-footer { justify-content: space-between; padding-top: 16px; border-top: 1px solid var(--line); }
.scope-source { background: var(--soft); padding: 12px; white-space: pre-wrap; overflow-wrap:anywhere; border-radius: 8px; color: var(--reading); font-size: 14px; }
.scope-item legend { max-width: 100%; overflow-wrap: anywhere; }
.application-footer strong { color: var(--blue-dark); }
@media (max-width: 540px) {
  .application-actions { width: 100%; }
  .application-actions .primary { flex: 1; }
}
</style>

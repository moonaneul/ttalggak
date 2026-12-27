<script setup lang="ts">
import DateInput from './DateInput.vue'
import HelpTip from './HelpTip.vue'
import { daysUntil } from './application-review'
import { computed, useId } from 'vue'
import WonInput from './WonInput.vue'
const budget = defineModel<'NEGOTIABLE' | 'AMOUNT'>('budget', { required: true })
const amount = defineModel<number | null>('amount', { required: true })
const deadline = defineModel<'NEGOTIABLE' | 'DATE'>('deadline', { required: true })
const date = defineModel<string | null>('date', { required: true })
const id = useId()
const remaining = computed(() => daysUntil(date.value))
</script>

<template>
  <div class="terms-choice">
    <div class="choice-row">
      <fieldset>
        <legend><HelpTip label="예산 협의"><template #anchor>예산</template>협의를 고르면 개발자 견적을 보고 금액을 정할 수 있어요.</HelpTip></legend>
        <label><input v-model="budget" type="radio" :name="id + '-budget'" value="NEGOTIABLE">협의</label>
        <label><input v-model="budget" type="radio" :name="id + '-budget'" value="AMOUNT">금액 입력</label>
      </fieldset>
      <label>예산 금액 (원)
        <WonInput v-if="budget === 'AMOUNT'" v-model="amount" placeholder="예) 1,500,000" />
        <input v-else disabled placeholder="상담 후 결정">
      </label>
    </div>
    <div class="choice-row">
      <fieldset>
        <legend><HelpTip label="납기 협의"><template #anchor>희망 납기</template>협의를 고르면 개발자와 상의해서 완료일을 정해요.</HelpTip></legend>
        <label><input v-model="deadline" type="radio" :name="id + '-date'" value="NEGOTIABLE">협의</label>
        <label><input v-model="deadline" type="radio" :name="id + '-date'" value="DATE">날짜 지정</label>
      </fieldset>
      <label>희망 완료일
        <DateInput confirm-picker aria-label="희망 완료일" v-if="deadline === 'DATE'" v-model="date" type="date" required />
        <input v-else disabled placeholder="상담 후 결정">
      </label>
      <p v-if="deadline === 'DATE' && remaining !== null" role="status">{{ remaining > 0 ? '희망 완료일까지 D-' + remaining + ' · ' + remaining + '일 남았어요.' : remaining === 0 ? 'D-Day · 희망 완료일이 오늘이에요.' : '희망 완료일이 ' + Math.abs(remaining) + '일 지났어요.' }}</p>
    </div>
  </div>
</template>

<style scoped>
.terms-choice { display:grid; grid-template-columns:repeat(auto-fit,minmax(min(100%,232px),1fr)); gap:24px; background:var(--soft); padding:20px; border-radius:12px; }
.choice-row { display:grid; gap:14px; align-content:start; min-width:0; }
.team-app .choice-row fieldset { display:flex; flex-wrap:wrap; gap:6px 18px; border:0; min-width:0; padding:0; margin:0; }
.team-app .choice-row legend { padding:0; font-size:16px; font-weight:700; margin-bottom:8px; }
.team-app .choice-row fieldset label { display:flex; align-items:center; gap:6px; cursor:pointer; font-weight:500; }
.team-app .choice-row input[type=radio] { margin:0; }
.team-app .choice-row > label { display:grid; gap:6px; font-size:13px; color:var(--muted); min-width:0; }
.team-app .choice-row > label input { min-width:0; width:100%; height:46px; }
.choice-row input:disabled { background:transparent; border-style:dashed; }
</style>

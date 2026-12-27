<script setup lang="ts">
import { displayText } from "./display-label"
import type { RouteLocationRaw } from 'vue-router'
import { postingState, type Summary } from './policy-api'
import { won } from './contract-format'

withDefaults(defineProps<{
  posting: Summary
  to?: RouteLocationRaw
  heading?: 'h2' | 'h3'
  mine?: boolean
}>(), { heading: 'h2' })
defineEmits<{ open: [] }>()

const closing = new Intl.DateTimeFormat('ko-KR', {
  month: 'numeric', day: 'numeric', hour: '2-digit', minute: '2-digit',
  hourCycle: 'h23', timeZone: 'Asia/Seoul',
})
</script>

<template>
  <article class="job-card">
    <div class="job-heading">
      <component :is="heading" class="job-title">
        <RouterLink v-if="to" class="job-open" :to="to">{{ displayText(posting.title) }}</RouterLink>
        <button v-else type="button" class="job-open" @click="$emit('open')">{{ displayText(posting.title) }}</button>
      </component>
      <span v-if="mine || posting.status !== 'OPEN'" class="badge" :data-state="posting.status">
        {{ postingState(posting.status) }}
      </span>
    </div>
    <div class="job-budget">
      <strong>{{ posting.budgetAmountWon == null ? '예산 협의' : won(posting.budgetAmountWon) }}</strong>
    </div>
    <div class="job-facts">
      <span v-if="posting.desiredCompletionDate">희망 납기 <time :datetime="posting.desiredCompletionDate">{{ posting.desiredCompletionDate.replaceAll('-', '.') }}</time></span>
      <span v-else>일정 협의</span>
      <span v-if="posting.applicantCount != null">지원 {{ posting.applicantCount.toLocaleString('ko-KR') }}명</span>
      <span v-if="mine && posting.status === 'OPEN' && posting.recruitDeadline">
        모집 마감 <time :datetime="posting.recruitDeadline">{{ closing.format(new Date(posting.recruitDeadline)) }}</time>
      </span>
    </div>
    <div v-if="$slots.default" class="job-extra"><slot /></div>
  </article>
</template>

<style scoped>
.job-card {
  position:relative; min-width:0; padding:21px 22px; display:flex; flex-direction:column; justify-content:center;
  border:1px solid var(--border); border-radius:14px; background:var(--paper);
  transition:border-color .15s, box-shadow .15s;
}
.job-card:has(.job-open:hover), .job-card:focus-within {
  border-color:#b9bdc3; box-shadow:0 4px 14px rgb(22 29 38 / 5%);
}
.job-heading { display:flex; align-items:flex-start; justify-content:space-between; gap:12px; margin-bottom:18px; }
.job-heading .badge { flex:none; }
.job-card .job-title { min-width:0; margin:0; font-size:18px; line-height:1.45; letter-spacing:-.03em; font-weight:700; }
.team-app .job-card .job-open {
  display:-webkit-box; -webkit-line-clamp:2; -webkit-box-orient:vertical; overflow:hidden; width:100%;
  text-align:left; color:inherit; text-decoration:none; font:inherit; letter-spacing:inherit;
  word-break:keep-all; overflow-wrap:anywhere; padding:0; border:0; background:none; min-height:0; white-space:normal;
}
.job-open::after { content:''; position:absolute; inset:0; border-radius:14px; }
.job-extra { position:relative; margin-top:14px; }
.job-budget { font-size:20px; letter-spacing:-.025em; line-height:1.4; }
.job-budget strong { white-space:nowrap; font-weight:750; }
.job-facts { display:flex; flex-wrap:wrap; gap:5px 0; margin-top:6px; font-size:14px; line-height:1.5; color:var(--muted); }
.job-facts span { white-space:nowrap; }
.job-facts span + span::before { content:'·'; margin:0 9px; }
@media(max-width:560px) { .job-card { padding:18px; } .job-heading { margin-bottom:14px; } }
</style>

<script setup lang="ts">
import { computed } from 'vue'
import { won, signedWon, signedDays } from './contract-format'
const props = defineProps<{
  beforeAmount: number; beforeDays: number; afterAmount: number | null; afterDays: number | null
  beforeLabel: string; afterLabel: string
}>()
const amountDelta = computed(() => props.afterAmount === null ? null : props.afterAmount - props.beforeAmount)
const daysDelta = computed(() => props.afterDays === null ? null : props.afterDays - props.beforeDays)
</script>

<template>
  <dl class="contract-impact" aria-label="계약 금액과 기간 비교">
    <div class="impact-head" aria-hidden="true"><dt>항목</dt><dd>{{ beforeLabel }}</dd><dd>변동</dd><dd>{{ afterLabel }}</dd></div>
    <div v-for="line in [
      { label:'계약 금액', before:won(beforeAmount), delta:amountDelta, change: signedWon, after:afterAmount === null ? null : won(afterAmount) },
      { label:'작업 기간', before:beforeDays + '일', delta:daysDelta, change: signedDays, after:afterDays === null ? null : afterDays + '일' }
    ]" :key="line.label">
      <dt>{{ line.label }}</dt>
      <dd><span class="sr-only">{{ beforeLabel }}</span>{{ line.before }}</dd>
      <dd :class="{ changed:line.delta }"><span class="sr-only">변동</span>
        <template v-if="line.delta === 0">변동 없음</template>
        <template v-else>{{ line.delta === null ? '입력 확인' : line.change(line.delta) }}</template>
      </dd>
      <dd><span class="sr-only">{{ afterLabel }}</span>{{ line.after ?? '입력 확인' }}</dd>
    </div>
  </dl>
</template>

<style scoped>
.contract-impact { margin:0; font-variant-numeric:tabular-nums; container-type:inline-size; }
.contract-impact > div { display:grid; grid-template-columns:80px 1fr .8fr 1fr; align-items:center; gap:8px; padding:18px 14px; border-bottom:1px solid var(--border); font-size:16px; }
.contract-impact > .impact-head { background:var(--soft); padding-block:12px; font-size:14px; color:var(--muted); }
.contract-impact dt { font-weight:650; }
.contract-impact dd { margin:0; text-align:right; overflow-wrap:anywhere; }
.contract-impact div:not(.impact-head) dd:last-child { font-weight:750; }
.changed { color:var(--blue-dark); font-weight:650; }
@container (max-width:550px) {
  .contract-impact > div { grid-template-columns:1fr .86fr 1fr; padding:12px 0; font-size:14px; }
  .contract-impact dt { grid-column:1/-1; }
  .impact-head dt { display:none; }
  .contract-impact > .impact-head { font-size:12px; }
  .contract-impact dd:first-of-type { text-align:left; }
}
</style>

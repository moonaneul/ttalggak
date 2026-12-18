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
    <div class="impact-before">
      <dt>{{ beforeLabel }}</dt>
      <dd class="impact-amount">{{ won(beforeAmount) }}</dd>
      <dd class="impact-days">작업 기간 {{ beforeDays }}일</dd>
    </div>
    <div class="impact-delta">
      <dt>증감</dt>
      <dd class="impact-amount" :data-delta="amountDelta === null ? undefined : amountDelta === 0 ? 'equal' : 'changed'">{{ amountDelta === null ? '입력 확인' : signedWon(amountDelta) }}</dd>
      <dd class="impact-days">{{ daysDelta === null ? '기간 입력 확인' : signedDays(daysDelta) }}</dd>
    </div>
    <div class="impact-after">
      <dt>{{ afterLabel }}</dt>
      <dd class="impact-amount">{{ afterAmount === null ? '입력 확인' : won(afterAmount) }}</dd>
      <dd class="impact-days">{{ afterDays === null ? '기간 입력 확인' : `작업 기간 ${afterDays}일` }}</dd>
    </div>
  </dl>
</template>

<style scoped>
.contract-impact { display: grid; grid-template-columns: repeat(3,minmax(0,1fr)); gap: 8px; margin: 0; }
.contract-impact > div { display: grid; align-content: start; gap: 6px; min-width: 0; border: 1px solid var(--border); border-radius: 11px; padding: 14px; }
.contract-impact dt { color: var(--muted); font-size: 13px; font-weight: 650; }
.contract-impact dd { margin: 0; overflow-wrap: anywhere; }
.impact-amount { font-size: clamp(16px, 2vw, 24px); font-weight: 780; letter-spacing: -.03em; font-variant-numeric: tabular-nums; }
.impact-days { color: var(--muted); font-size: 13px; }
.impact-delta { background: var(--soft); }
.impact-amount[data-delta="changed"] { color: var(--accent); }
.impact-after { background: var(--accent-soft); border-color: var(--accent) !important; }
.impact-after dt, .impact-after .impact-amount { color: var(--accent); }
@media (max-width: 540px) {
  .contract-impact { grid-template-columns: 1fr; gap: 6px; }
  .contract-impact > div { grid-template-columns: minmax(0,1fr) auto; align-items: baseline; gap: 4px 12px; padding: 11px 13px; }
  .impact-days { grid-column: 1/-1; }
}
</style>

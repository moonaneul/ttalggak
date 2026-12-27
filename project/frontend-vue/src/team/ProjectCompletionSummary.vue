<script setup lang="ts">
import { ArrowRight, FileCheck2, ListChecks } from 'lucide-vue-next'
import { computed } from 'vue'
import type { Completion } from './change-api'
import { won } from './contract-format'

const props = defineProps<{ completion: Completion }>()
const summary = computed(() => props.completion.summary)
const finalDelivery = computed(() => summary.value.deliveries.find(row => row.deliveryId === summary.value.finalDeliveryId))
const acceptedInspection = computed(() => summary.value.inspections.find(row => row.inspectionId === summary.value.acceptedInspectionId))
const clock = new Intl.DateTimeFormat('ko-KR', { dateStyle: 'medium', timeStyle: 'short', timeZone: 'Asia/Seoul' })
</script>

<template>
  <header class="finished-total">
    <div><span>수령 확인 총액</span>
      <strong>{{ won(summary.settlement.receivedTotalWon) }}</strong>
    </div>
    <div><span class="badge" data-state="COMPLETE">정산 완료</span>
      <time :datetime="completion.completedAt">{{ clock.format(new Date(completion.completedAt)) }} 완료</time>
    </div>
  </header>
  <dl class="completion-facts">
    <div><dt><FileCheck2 :size="18" aria-hidden="true" /> 완료 기준 계약</dt>
      <dd><RouterLink :to="{ name: 'contract-copy', params: { workspaceId: completion.workspaceId, version: summary.finalAgreement.versionNo } }">
        {{ summary.finalAgreement.versionNo }}차 계약 사본 <ArrowRight :size="16" aria-hidden="true" />
      </RouterLink></dd>
    </div>
    <div><dt><ListChecks :size="18" aria-hidden="true" /> 최종 납품과 검수</dt>
      <dd>
        <span v-if="finalDelivery">납품본 #{{ finalDelivery.deliveryNo }} · </span>
        <RouterLink :to="{ name: 'projects', query: { workspace: completion.workspaceId, inspection: summary.acceptedInspectionId } }">
          {{ acceptedInspection ? `검수 ${acceptedInspection.attemptNo}차 결과` : '최종 검수 결과' }} <ArrowRight :size="16" aria-hidden="true" />
        </RouterLink>
      </dd>
    </div>

  </dl>
</template>

<style scoped>
.finished-total { display:flex; justify-content:space-between; align-items:center; gap:18px; flex-wrap:wrap; border-radius:16px; padding:clamp(18px,3vw,30px); color:white; background:#213246; }
.finished-total div { display:grid; gap:10px; justify-items:start; }
.finished-total strong { font-size:clamp(24px,3vw,34px); letter-spacing:-.03em; font-variant-numeric:tabular-nums; }
.finished-total time { color:#dee8f2; font-size:14px; }
.completion-facts { display:grid; grid-template-columns:repeat(auto-fit,minmax(min(100%,260px),1fr)); gap:16px; margin:0; }
.completion-facts > div { padding:20px; border:1px solid var(--border); border-radius:14px; }
.completion-facts :is(dt,dd,a) { display:flex; gap:8px; align-items:center; flex-wrap:wrap; }
.completion-facts dt { color:#506178; font-size:15px; }
.completion-facts dd { margin:16px 0 0; font-size:17px; }
.completion-facts a { font-weight:650; color:#204e89; }
.completion-facts a:hover { text-decoration:underline; text-underline-offset:4px; }
@media(min-width:680px) { .finished-total div:last-child { justify-items:end; } }
</style>

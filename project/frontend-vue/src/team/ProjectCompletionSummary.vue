<script setup lang="ts">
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
  <dl class="facts">
    <div><dt>프로젝트 완료 시각</dt>
      <dd><time :datetime="completion.completedAt">{{ clock.format(new Date(completion.completedAt)) }}</time> (한국 시간)</dd>
    </div>
    <div><dt>완료 기준 계약</dt>
      <dd><RouterLink :to="{ name: 'contract-copy', params: { workspaceId: completion.workspaceId, version: summary.finalAgreement.versionNo } }">
        확정 계약 v{{ summary.finalAgreement.versionNo }}
      </RouterLink></dd>
    </div>
    <div><dt>최종 납품과 검수</dt>
      <dd>
        <span v-if="finalDelivery">납품 {{ finalDelivery.deliveryNo }}차 · </span>
        <RouterLink :to="{ name: 'projects', query: { workspace: completion.workspaceId, inspection: summary.acceptedInspectionId } }">
          {{ acceptedInspection ? `검수 ${acceptedInspection.attemptNo}차 결과` : '최종 검수 결과' }}
        </RouterLink>
      </dd>
    </div>
    <div><dt>수령 확인 총액</dt><dd>{{ won(summary.settlement.receivedTotalWon) }}</dd></div>
  </dl>
  <details>
    <summary>완료 기록 식별 정보</summary>
    <p>완료 이력 해시 <code>{{ completion.snapshotHash }}</code></p>
  </details>
</template>

<style scoped>
a { text-decoration: underline; }
details p { overflow-wrap: anywhere; }
</style>

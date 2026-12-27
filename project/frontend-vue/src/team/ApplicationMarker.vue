<script setup lang="ts">
import { computed } from 'vue'
import { Check, Clock3, Minus } from 'lucide-vue-next'
import { applicationLabels } from './recruitment'

const props = defineProps<{ status: string }>()
const icon = computed(() => {
  if (['OFFERED', 'RECONFIRM'].includes(props.status)) return Clock3
  if (['WITHDRAWN', 'CLOSED', 'NOT_SELECTED'].includes(props.status)) return Minus
  return Check
})
</script>

<template>
  <span class="application-marker badge" :data-state="status" :data-application-status="status">
    <component :is="icon" :size="14" :stroke-width="2.5" aria-hidden="true" />
    {{ applicationLabels[status] ?? status }}
  </span>
</template>

<style scoped>
.application-marker { display: inline-flex; align-items: center; gap: 4px; white-space:nowrap; }
.team-app .application-marker:is([data-application-status="OFFERED"], [data-application-status="RECONFIRM"]) {
  background: var(--yellow-soft); color: var(--yellow-text);
}
.team-app .application-marker:is([data-application-status="CLOSED"], [data-application-status="WITHDRAWN"], [data-application-status="NOT_SELECTED"]) {
  background: var(--soft); color: var(--muted);
}
</style>

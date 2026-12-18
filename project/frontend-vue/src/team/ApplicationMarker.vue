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
  <span class="application-marker" :data-application-status="status">
    <span class="application-icon"><component :is="icon" :size="15" aria-hidden="true" /></span>
    <span class="application-copy"><small>내 지원</small><strong>{{ applicationLabels[status] ?? status }}</strong></span>
  </span>
</template>

<style scoped>
.application-marker { display: inline-flex; align-items: center; gap: 8px; color: var(--ink); }
.application-icon { display: grid; place-items: center; width: 28px; height: 28px; border-radius: 50%; background: var(--primary); color: white; flex: none; }
.application-marker:is([data-application-status="OFFERED"], [data-application-status="RECONFIRM"]) .application-icon {
  background: var(--yellow-soft); color: var(--yellow-text);
}
.application-marker:is([data-application-status="CLOSED"], [data-application-status="WITHDRAWN"], [data-application-status="NOT_SELECTED"]) .application-icon {
  background: var(--soft); color: var(--muted);
}
.application-copy { display: grid; line-height: 1.25; }
.application-copy small { font-size: 11px; }
.application-copy strong { font-size: 14px; }
</style>

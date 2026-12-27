<script setup lang="ts">
import { RefreshCw } from 'lucide-vue-next'
import HelpTip from './HelpTip.vue'
defineProps<{ label:string }>()
defineEmits<{ reload:[] }>()
</script>
<template>
  <HelpTip :label="label" anchor-only>
    <template #anchor="{ id }">
      <button class="reload-action" type="button" :aria-label="label" :aria-describedby="id" @click="$emit('reload')"><RefreshCw :size="16" aria-hidden="true" /></button>
    </template>
    {{ label }}
  </HelpTip>
</template>
<style scoped>
.team-app button.reload-action { display:inline-grid; place-items:center; min-height:36px; width:36px; padding:0; border:0; border-radius:50%; color:var(--muted); background:transparent; }
.team-app button.reload-action:is(:hover,:focus-visible) { color:var(--ink); background:var(--soft); }
</style>

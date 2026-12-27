<script setup lang="ts">
import { computed } from 'vue'

const props = defineProps<{ sections: [string,string,unknown][] }>()
const visible = computed(() => props.sections.filter(([, , available]) => available))
function jump(id: string) {
  const section = document.getElementById(id)
  if (!section) return
  section.focus({ preventScroll:true })
  section.scrollIntoView({ block:'start' })
}
</script>

<template>
  <nav v-if="visible.length > 1" class="section-links" aria-label="바로 이동">
    <button v-for="[id,label] in visible" :key="id" type="button" :aria-controls="id" @click="jump(id)">{{ label }}</button>
  </nav>
</template>

<style scoped>
.section-links { display:flex; flex-wrap:wrap; gap:6px; margin:4px 0 12px; }
.team-app .section-links button { font-size:14px; border-radius:18px; padding:7px 13px; min-height:36px; }
</style>

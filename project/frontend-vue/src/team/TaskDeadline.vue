<script setup lang="ts">
import { computed } from 'vue'
import type { DashboardAction } from './change-api'

const props = defineProps<{ task: DashboardAction; reviewOnly?: boolean }>()
const review = computed(() => props.task.targetType === 'INSPECTION' || props.task.targetType === 'INSPECTION_HELP')
const dueFormat = new Intl.DateTimeFormat('ko-KR', { dateStyle: 'medium', timeStyle: 'short', timeZone: 'Asia/Seoul' })
</script>

<template>
  <small v-if="task.dueAt && (!reviewOnly || review)" class="task-due">
    {{ review ? '계약상 검수 기한' : '기한' }}
    <time :datetime="task.dueAt">{{ dueFormat.format(new Date(task.dueAt)) }}</time>
    <span v-if="task.overdue" class="task-overdue">기한 지남</span>
  </small>
</template>

<style scoped>
.task-due { color: var(--muted); }
.task-overdue { color: var(--red-text); font-weight: 650; }
</style>

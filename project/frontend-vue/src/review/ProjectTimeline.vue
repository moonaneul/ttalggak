<script setup lang="ts">
import { computed, ref } from 'vue'
import { CalendarDays, ChevronRight } from 'lucide-vue-next'
import { demoDate, scheduleFeatures } from './timeline'
import { developerName, journey, latestContract } from './journey'

const contract = computed(() => latestContract())
const days = computed(() => contract.value?.days ?? 1)
const bound = computed(() => days.value + 2)
const delivered = computed(() => journey.deliveries.length > 0)
const today = computed(() => delivered.value ? days.value : Math.min(3, days.value))
const assignee = computed(() => developerName())
const selected = ref('메뉴 소개')
const ticks = computed(() => Array.from(new Set([0, Math.ceil(days.value / 3), Math.ceil(days.value * 2 / 3), days.value])))
const position = (day: number) => (day + 1) / bound.value * 100
const tasks = computed(() => {
  const baseDays = journey.revisions[0]?.days ?? days.value
  const functions = scheduleFeatures.filter(row => contract.value?.features.includes(row.feature))
  const rows = functions.map((row, i) => ({
    id: row.feature,
    title: row.title,
    detail: row.detail,
    start: Math.floor((baseDays - 1) * (i / functions.length)),
    end: Math.max(1, Math.ceil((baseDays - 1) * ((i + 1) / functions.length))),
    assignee: assignee.value, milestone: false,
  }))
  if (contract.value?.reminder) rows.push({ id: 'reminder', title: '방문 전날 자동 안내 문자', detail: contract.value.reminder, start: Math.max(0, baseDays - 1), end: days.value, assignee: assignee.value, milestone: false })
  return [
    { id: 'sign', title: '요구사항 및 계약 확정', detail: '의뢰인과 개발자가 개발 범위·금액·기간에 동의했어요.', start: 0, end: 0, assignee: '의뢰인과 개발자', milestone: true },
    ...rows,
    { id: 'deliver', title: '납품 및 검수', detail: '개발자가 결과물을 제출하면 의뢰인이 계약 기준에 맞춰 확인해요.', start: days.value, end: days.value, assignee: '의뢰인과 개발자', milestone: true },
  ].map(task => ({
    ...task, status: task.id === 'sign' || (task.id === 'deliver' ? journey.accepted : delivered.value || task.end < today.value) ? '완료'
      : task.id === 'deliver' ? delivered.value ? '진행 중' : '예정'
        : task.start <= today.value ? '진행 중' : '예정',
  }))
})
const current = computed(() => tasks.value.find(task => task.id === selected.value) ?? tasks.value[0])
</script>

<template>
  <section class="panel workflow-panel project-timeline" aria-labelledby="timeline-title">
    <header class="panel-heading">
      <span class="soft-icon"><CalendarDays :size="20" /></span>
      <div><h2 id="timeline-title">작업 일정</h2><p>계약 v{{ contract?.version }} 기준 · 날짜와 작업 상태는 시연용</p></div>
      <span class="status panel-status">오늘 {{ demoDate(today) }}</span>
    </header>
    <div class="timeline-body">
      <div class="timeline-axis" aria-hidden="true"><span>작업 / 담당자</span><div><span v-for="tick in ticks" :key="tick" :style="{ left: position(tick) + '%' }">{{ demoDate(tick) }}</span></div><span>상태</span></div>
      <ol class="timeline-rows">
        <li v-for="task in tasks" :key="task.id">
          <button type="button" :aria-pressed="task.id === current.id" :data-state="task.status" @click="selected = task.id">
            <span class="task-text"><strong>{{ task.title }}</strong><small>{{ task.assignee }} · {{ demoDate(task.start) }}<template v-if="task.start !== task.end">–{{ demoDate(task.end) }}</template><template v-if="task.milestone"> · 주요 일정</template></small></span>
            <span class="task-track" aria-hidden="true"><i class="today-line" :style="{ left: position(today) + '%' }"></i><i class="task-bar" :class="{ milestone: task.milestone }" :style="{ left: position(task.start) + '%', width: ((task.end - task.start) / bound * 100) + '%' }"></i></span>
            <span class="task-status">{{ task.status }}</span><ChevronRight class="task-touch" :size="16" aria-hidden="true" />
          </button>
        </li>
      </ol>
      <div class="task-detail" aria-live="polite">
        <strong>{{ current.title }}</strong><p>{{ current.detail }}</p>
        <small>{{ current.assignee }} · {{ demoDate(current.start) }}<template v-if="current.start !== current.end">–{{ demoDate(current.end) }}</template> · {{ current.status }}</small>
      </div>
      <p v-if="journey.amendment && contract?.version === 1" class="timeline-pending">협의 중인 제안은 {{ demoDate(days + journey.amendment.days) }} 납품 예정이에요. 현재 확정 일정은 {{ demoDate(days) }}까지예요.</p>
    </div>
  </section>
</template>

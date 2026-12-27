<script setup lang="ts">
import { displayText } from "./display-label"
import { computed, nextTick, onMounted, ref } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'
import { ArrowRight, ClipboardCheck, Clock3 } from 'lucide-vue-next'
import { ApiError, taskList, type TaskGroup } from './change-api'
import { taskRoute, waitingTaskRoute } from './dashboard-links'
import TaskDeadline from './TaskDeadline.vue'

const router = useRouter()
const route = useRoute()
const heading = ref<HTMLElement>()
const tasks = ref<TaskGroup[]>([])
const cursor = ref<string | null>(null)
const busy = ref(true)
const error = ref('')
const waitingLabels: Record<string, string> = {
  RESPOND_DIRECT_INVITATION: '초대한 개발자의 답을 기다리고 있어요',
  SUBMIT_APPLICATION: '지원을 요청한 개발자의 답을 기다리고 있어요',
  RESPOND_SELECTION_OFFER: '선정한 개발자의 답을 기다리고 있어요',
  CONFIRM_DELIVERY_ACCESS: '의뢰인이 자료를 열 수 있는지 확인할 차례예요',
  INSPECT_DELIVERY: '이제 의뢰인이 결과물을 검수할 차례예요',
  ACCEPT_INSPECTION: '의뢰인이 검수를 마치기를 기다리고 있어요',
  REQUEST_CORRECTION: '의뢰인의 검수 결과를 기다리고 있어요',
  PROVIDE_REVIEW_HELP: '개발자의 설명이나 증빙을 기다리고 있어요',
  RECHECK_AFTER_HELP: '의뢰인이 보완 자료를 다시 확인할 차례예요',
}

const sections = computed(() => [
  {
    id: 'action', title: '지금 할 일', icon: ClipboardCheck, empty: '지금 할 일이 없어요.',
    items: tasks.value.flatMap(group => group.myTasks.map(task => ({ group, task, to: taskRoute(group, task) }))),
  },
  {
    id: 'waiting', title: '상대방 응답 대기', icon: Clock3, empty: '상대방의 답을 기다리는 일이 없어요.',
    items: tasks.value.flatMap(group => group.waitingForOther.map(task => ({
      group, task, to: waitingTaskRoute(group, task),
    }))),
  },
])

async function load(append = false) {
  busy.value = true
  error.value = ''
  try {
    const page = await taskList(append ? cursor.value ?? undefined : undefined)
    tasks.value = append ? [...tasks.value, ...page.items] : page.items
    cursor.value = page.nextCursor
  } catch (cause) {
    if (cause instanceof ApiError && cause.status === 401) await router.replace({ name: 'login' })
    else error.value = '할 일을 불러오지 못했어요.'
  } finally {
    busy.value = false
  }
}

onMounted(async () => {
  await load()
  if (route.query.section === 'tasks') {
    await nextTick()
    heading.value?.focus()
  }
})
</script>

<template>
  <header class="page-head">
    <h1 ref="heading" tabindex="-1">내 할 일</h1>
    <RouterLink to="/notifications" class="button-link">최근 알림 보기 <ArrowRight :size="15" aria-hidden="true" /></RouterLink>
  </header>
  <p v-if="busy" role="status" class="muted">할 일을 확인하는 중…</p>
  <div v-if="error" class="error">
    <p role="alert">{{ error }}</p>
    <button type="button" :disabled="busy" @click="load()">다시 불러오기</button>
  </div>
  <div class="task-columns">
    <section v-for="section in sections" :key="section.id" class="panel task-column" :aria-labelledby="'tasks-' + section.id">
      <h2 :id="'tasks-' + section.id"><component :is="section.icon" :size="19" aria-hidden="true" /> {{ displayText(section.title) }}</h2>
      <ul v-if="section.items.length" class="task-list">
        <li v-for="{ group, task, to } in section.items"
          :key="group.scopeKind + ':' + group.scopeId + ':' + task.code + ':' + task.targetId">
          <component :is="to ? RouterLink : 'div'" v-bind="to ? { to } : {}"
            class="task-line" :class="{ 'task-link': to }">
            <span class="task-copy">
              <span class="task-context">
                <span class="badge">{{ group.mySide === 'CLIENT' ? '의뢰' : '개발' }}</span>
                <span>{{ displayText(group.title) }}</span>
              </span>
              <strong>{{ section.id === 'waiting' ? (waitingLabels[task.code] ?? task.label) : task.label }}</strong>
              <TaskDeadline :task="task" />
              <small v-if="task.blockedReason">{{ task.blockedReason }}</small>
            </span>
            <ArrowRight v-if="to" :size="18" aria-hidden="true" />
          </component>
        </li>
      </ul>
      <p v-else-if="!busy && !error" class="muted">{{ section.empty }}</p>
    </section>
  </div>
  <button v-if="cursor" type="button" :disabled="busy" @click="load(true)">할 일 더 보기</button>
</template>

<style scoped>
.task-columns { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 14px; align-items: start; }
.task-column h2 { display: flex; align-items: center; gap: 8px; margin-bottom: 13px; }
.task-list { list-style: none; margin: 0; padding: 0; }
.task-list > li { border-top: 1px solid var(--border); }
.task-line { display: flex; padding: 18px 5px; line-height: 1.55; }
.task-link { display: flex; justify-content: space-between; align-items: center; gap: 12px; color: inherit; text-decoration: none; }
.task-link:hover { background: var(--soft); }
.task-link svg { flex: none; }
.task-copy { display: grid; gap: 9px; min-width: 0; overflow-wrap: anywhere; }
.task-context { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; color: var(--muted); font-size: 13px; }
@media (max-width: 760px) { .task-columns { grid-template-columns: 1fr; gap: 0; } }
</style>

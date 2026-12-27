<script setup lang="ts">
import { displayText } from "./display-label"
import { computed, onMounted, ref } from 'vue'
import type { RouteLocationRaw } from 'vue-router'
import { ArrowRight } from 'lucide-vue-next'
import { projectLink, taskRoute } from './dashboard-links'
import { taskList, type TaskGroup } from './change-api'
import { errorMessage, negotiationLink, type DashboardProject } from './policy-api'

const props = defineProps<{ projects: DashboardProject[] }>()

const groups = ref<TaskGroup[]>([])
const cursor = ref<string | null>(null)
const busy = ref(false)
const error = ref('')
const sections = computed(() => [
  {
    id: 'my', title: '내가 할 일', empty: '지금 처리할 일이 없어요.',
    entries: groups.value.filter(group => group.myTasks.length).map(group => ({ group, actions: group.myTasks, link: destination(group) })),
  },
  {
    id: 'waiting', title: '상대방 응답 대기', empty: '응답을 기다리는 일이 없어요.',
    entries: groups.value.filter(group => group.waitingForOther.length).map(group => ({ group, actions: group.waitingForOther, link: destination(group) })),
  },
])

function destination(group: TaskGroup): { to: RouteLocationRaw; label: string } | undefined {
  const project = props.projects.find(row => row.workspaceId === group.workspaceId)
  for (const action of group.myTasks) {
    const to = taskRoute(group, action, project)
    if (to) return { to, label: action.label }
  }
  if (project) {
    const link = projectLink(project)
    if (link) return { to: link.to, label: link.text }
  }
  if (group.workspaceId) {
    if (group.phase !== 'NEGOTIATING') {
      return { to: { name: 'projects', query: { workspace: group.workspaceId } }, label: '프로젝트 열기' }
    }
    const project = props.projects.find(row => row.workspaceId === group.workspaceId)
    if (project) {
      const link = negotiationLink(project)
      return { to: link.to, label: link.text }
    }
  }
  if (group.scopeKind === 'SUPPORT_INVITATION' && group.mySide === 'DEVELOPER') {
    return { to: { name: 'support-requests' }, label: '받은 지원 요청' }
  }
  if (group.scopeKind === 'DIRECT_INVITATION') {
    const client = group.mySide === 'CLIENT'
    return { to: { name: client ? 'sent-invitations' : 'received-invitations' }, label: client ? '보낸 초대' : '받은 직접 초대' }
  }
  if (group.scopeKind === 'SELECTION_OFFER') {
    const client = group.mySide === 'CLIENT'
    return { to: { name: client ? 'postings' : 'applications' }, label: client ? '내 공고' : '내 지원' }
  }
}

const deadline = new Intl.DateTimeFormat('ko-KR', {
  timeZone: 'Asia/Seoul', month: 'numeric', day: 'numeric', hour: 'numeric', minute: '2-digit',
})

async function load(more = false) {
  if (busy.value) return
  busy.value = true
  error.value = ''
  try {
    const page = await taskList(more ? cursor.value ?? undefined : undefined)
    groups.value = more ? [...groups.value, ...page.items] : page.items
    cursor.value = page.nextCursor
  } catch (cause) {
    error.value = errorMessage(cause)
  } finally {
    busy.value = false
  }
}
onMounted(() => load())
</script>

<template>
  <div>
    <p v-if="busy" class="muted" role="status">할 일을 확인하는 중…</p>
    <div v-if="error" class="error">
      <p role="alert">{{ error }}</p>
      <button type="button" :disabled="busy" @click="load()">할 일 다시 불러오기</button>
    </div>
    <div class="task-board">
      <section v-for="section in sections" :key="section.id" class="panel task-column" :class="[section.id, { 'is-empty': !section.entries.length }]"
        :aria-labelledby="'task-' + section.id">
        <header class="task-heading">
          <h2 :id="'task-' + section.id">{{ displayText(section.title) }}</h2>
          <span v-if="section.entries.length" class="badge">{{ section.entries.length }}건</span>
        </header>
        <p v-if="!busy && !error && !section.entries.length" class="muted">{{ section.empty }}</p>
        <div v-if="section.entries.length" class="task-entries">
          <article v-for="{ group, actions, link } in section.entries" :key="group.scopeKind + ':' + group.scopeId" class="task-entry">
            <h3>{{ displayText(group.title) }}</h3>
            <ul>
              <li v-for="(action, index) in actions" :key="action.code + ':' + index">
                {{ action.label }}
                <small v-if="action.dueAt">{{ action.overdue ? '기한 지남' : '기한 ' + deadline.format(new Date(action.dueAt)) }}</small>
                <small v-if="action.blockedReason">{{ action.blockedReason }}</small>
              </li>
            </ul>
            <RouterLink v-if="link" :to="link.to" class="text-link">
              {{ link.label }} <ArrowRight :size="15" aria-hidden="true" />
            </RouterLink>
          </article>
        </div>
      </section>
    </div>
    <button v-if="cursor" type="button" :disabled="busy" @click="load(true)">할 일 더 보기</button>
  </div>
</template>

<style scoped>
.task-board { display: grid; grid-template-columns: minmax(0, 3fr) minmax(0, 2fr); gap: 16px; align-items: start; }
.task-column { display: grid; gap: 14px; margin: 0; }
.task-column.my { border-top: 3px solid #2456d8; }
.task-heading { display: flex; justify-content: space-between; align-items: center; gap: 8px; }
.task-entries { display: grid; gap: 12px; }
.task-board:has(.is-empty):has(.task-column:not(.is-empty)) .task-entries {
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 210px), 1fr));
}
.task-entry { border-top: 1px solid var(--border); display: grid; gap: 7px; padding-top: 12px; overflow-wrap: anywhere; }
.task-entry small { display: block; }
.task-entry ul { margin: 0; padding-inline-start: 1.2rem; }
.task-entry a { display: inline-flex; align-items: center; gap: 6px; justify-self: start; }
@media (min-width: 850px) {
  .task-board:has(.my.is-empty):has(.waiting:not(.is-empty)) { grid-template-columns: minmax(185px, 1fr) minmax(0, 3fr); }
  .task-board:has(.waiting.is-empty):has(.my:not(.is-empty)) { grid-template-columns: minmax(0, 3fr) minmax(185px, 1fr); }
}
@media (max-width: 650px) { .task-board { grid-template-columns: minmax(0, 1fr); } }
</style>

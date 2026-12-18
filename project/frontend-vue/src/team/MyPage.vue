<script setup lang="ts">
import { computed, nextTick, onMounted, ref, shallowRef } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'
import { ArrowRight, ClipboardCheck, Clock3 } from 'lucide-vue-next'
import { ApiError, projectList, taskList } from './change-api'
import { useAuthStore } from './auth-store'
import { projectLink, taskRoute, waitingTaskRoute } from './dashboard-links'
import { phaseName } from './policy-api'
import TaskDeadline from './TaskDeadline.vue'

const router = useRouter()
const route = useRoute()
const auth = useAuthStore()
const heading = ref<HTMLElement>()

function useDashboardList<T>(fetchPage: (cursor?: string) => Promise<{ items: T[]; nextCursor: string | null }>) {
  const items = shallowRef<T[]>([])
  const cursor = ref<string | null>(null)
  const busy = ref(false)
  const failed = ref(false)

  async function load() {
    if (busy.value) return
    busy.value = true
    failed.value = false
    try {
      const page = await fetchPage(cursor.value ?? undefined)
      items.value = cursor.value ? [...items.value, ...page.items] : page.items
      cursor.value = page.nextCursor
    } catch (cause) {
      if (cause instanceof ApiError && cause.status === 401 && auth.sessionExpired) {
        await router.replace({ name: 'login', query: { next: route.fullPath } })
      } else failed.value = true
    } finally {
      busy.value = false
    }
  }
  return { items, cursor, busy, failed, load }
}

const { items: tasks, cursor: taskCursor, busy: tasksBusy, failed: tasksFailed, load: loadTasks } = useDashboardList(taskList)
const { items: projects, cursor: projectCursor, busy: projectsBusy, failed: projectsFailed, load: loadProjects } = useDashboardList(projectList)
const projectRows = computed(() => projects.value.map(project => ({ project, link: projectLink(project) })))

const waitingLabels: Record<string, string> = {
  RESPOND_DIRECT_INVITATION: '직접 초대에 대한 응답을 기다리고 있어요',
  SUBMIT_APPLICATION: '보낸 지원 요청에 대한 응답을 기다리고 있어요',
  RESPOND_SELECTION_OFFER: '선정 요청에 대한 응답을 기다리고 있어요',
  CONFIRM_DELIVERY_ACCESS: '의뢰인의 납품본 접근 확인을 기다리고 있어요',
  INSPECT_DELIVERY: '의뢰인의 납품 검수를 기다리고 있어요',
  ACCEPT_INSPECTION: '의뢰인의 검수 완료를 기다리고 있어요',
  REQUEST_CORRECTION: '의뢰인의 검수 결과를 기다리고 있어요',
  PROVIDE_REVIEW_HELP: '개발자의 설명이나 증빙을 기다리고 있어요',
  RECHECK_AFTER_HELP: '의뢰인의 보완 자료 재확인을 기다리고 있어요',
}

const sections = computed(() => [
  {
    id: 'action', title: '지금 할 일', icon: ClipboardCheck, empty: '지금 바로 할 일이 없어요.',
    items: tasks.value.flatMap(group => group.myTasks.map(task => ({ group, task, to: taskRoute(group, task) }))),
  },
  {
    id: 'waiting', title: '상대방 응답 대기', icon: Clock3, empty: '아직 기다리는 응답이 없어요.',
    items: tasks.value.flatMap(group => group.waitingForOther.map(task => ({
      group, task, to: waitingTaskRoute(group, task),
    }))),
  },
])

onMounted(async () => {
  void loadProjects()
  await loadTasks()
  if (route.query.section === 'tasks') {
    await nextTick()
    heading.value?.focus()
  }
})
</script>

<template>
  <header class="page-head">
    <div>
      <h1>마이페이지</h1>
      <p v-if="auth.member" class="muted">{{ auth.member.nickname }} 님</p>
    </div>
    <div class="actions">
      <RouterLink class="button-link" :to="{ name: 'profile' }">개발자 프로필</RouterLink>
      <RouterLink class="button-link" to="/account">회원정보</RouterLink>
    </div>
  </header>
  <div class="section-heading">
    <h2 ref="heading" tabindex="-1">내 할 일</h2>
    <RouterLink to="/notifications" class="text-link">최근 알림 보기 <ArrowRight :size="15" aria-hidden="true" /></RouterLink>
  </div>
  <p v-if="tasksBusy" role="status" class="muted">할 일을 확인하는 중…</p>
  <div v-if="tasksFailed" class="error">
    <p role="alert">할 일을 불러오지 못했어요.</p>
    <button type="button" @click="loadTasks">다시 불러오기</button>
  </div>
  <div class="task-columns">
    <section v-for="section in sections" :key="section.id" class="panel task-column" :aria-labelledby="'tasks-' + section.id">
      <h3 :id="'tasks-' + section.id"><component :is="section.icon" :size="19" aria-hidden="true" /> {{ section.title }}</h3>
      <ul v-if="section.items.length" class="task-list">
        <li v-for="{ group, task, to } in section.items"
          :key="group.scopeKind + ':' + group.scopeId + ':' + task.code + ':' + task.targetId">
          <component :is="to ? RouterLink : 'div'" v-bind="to ? { to } : {}"
            class="task-line" :class="{ 'task-link': to }">
            <span class="task-copy">
              <span class="task-context">
                <span class="badge">{{ group.mySide === 'CLIENT' ? '의뢰' : '개발' }}</span>
                <span>{{ group.title }}</span>
              </span>
              <strong>{{ section.id === 'waiting' ? (waitingLabels[task.code] ?? task.label) : task.label }}</strong>
              <TaskDeadline :task="task" />
              <small v-if="task.blockedReason">{{ task.blockedReason }}</small>
            </span>
            <ArrowRight v-if="to" :size="18" aria-hidden="true" />
          </component>
        </li>
      </ul>
      <p v-else-if="!tasksBusy && !tasksFailed" class="muted">{{ section.empty }}</p>
    </section>
  </div>
  <button v-if="taskCursor && !tasksFailed" type="button" :disabled="tasksBusy" @click="loadTasks">할 일 더 보기</button>
  <section class="panel project-summary" aria-labelledby="projects-title">
    <div class="section-heading">
      <h2 id="projects-title">내 프로젝트</h2>
      <RouterLink class="text-link" :to="{ name: 'my-projects' }">전체 목록과 보관함 <ArrowRight :size="15" aria-hidden="true" /></RouterLink>
    </div>
    <p v-if="projectsBusy" role="status" class="muted">프로젝트를 불러오는 중…</p>
    <div v-if="projectsFailed" class="error">
      <p role="alert">프로젝트를 불러오지 못했어요.</p>
      <button type="button" @click="loadProjects">다시 불러오기</button>
    </div>
    <p v-else-if="!projectsBusy && !projectRows.length" class="muted">아직 참여 중인 프로젝트가 없어요.</p>
    <ul v-if="projectRows.length" class="task-list">
      <li v-for="{ project, link } in projectRows" :key="project.workspaceId" class="project-row">
        <div class="task-copy">
          <span class="task-context">
            <span class="badge" :data-state="project.phase">{{ phaseName(project.phase) }}</span>
            {{ project.mySide === 'CLIENT' ? '의뢰인' : '개발자' }}
          </span>
          <strong>{{ project.title }}</strong>
          <span v-if="project.nextAction && project.phase !== 'NEGOTIATION_CLOSED'">{{ project.nextAction.label }}</span>
        </div>
        <RouterLink v-if="link" :to="link.to" class="button-link">{{ link.text }}</RouterLink>
      </li>
    </ul>
    <button v-if="projectCursor && !projectsFailed" type="button" :disabled="projectsBusy" @click="loadProjects">프로젝트 더 보기</button>
  </section>
</template>

<style scoped>
.section-heading, .project-row { display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 8px 16px; }
.section-heading { margin-bottom: 8px; }
.section-heading h2 { margin: 0; }
.project-summary { margin-top: 18px; }
.project-row { padding-block: 14px; }
.task-columns { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 14px; align-items: start; }
.task-column h3 { display: flex; align-items: center; gap: 8px; margin-bottom: 13px; }
.task-list { list-style: none; margin: 0; padding: 0; }
.task-list > li { border-top: 1px solid var(--border); }
.task-line { padding: 12px 5px; }
.task-link { display: flex; justify-content: space-between; align-items: center; gap: 12px; color: inherit; text-decoration: none; }
.task-link:hover { background: var(--soft); }
.task-link svg { flex: none; }
.task-copy { display: grid; gap: 4px; min-width: 0; overflow-wrap: anywhere; }
.task-context { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; color: var(--muted); font-size: 13px; }
@media (max-width: 760px) { .task-columns { grid-template-columns: minmax(0, 1fr); gap: 8px; } }
</style>

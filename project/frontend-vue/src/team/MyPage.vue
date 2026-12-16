<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { negotiationLink, phaseName } from './policy-api'
import { useRouter } from 'vue-router'
import { useAuthStore } from './auth-store'
import { ApiError, currentMember, projectList, taskList } from './change-api'
import type { Project, TaskGroup } from './change-api'

const router = useRouter()
const auth = useAuthStore()
const member = ref('')
const projects = ref<Project[]>([])
const tasks = ref<TaskGroup[]>([])
const projectCursor = ref<string | null>(null)
const taskCursor = ref<string | null>(null)
const loading = ref(true)
const busy = ref(false)
const error = ref('')

function sideLabel(side: string) {
  return ({ CLIENT: '의뢰인', DEVELOPER: '개발자' } as Record<string, string>)[side] ?? '참여자'
}

async function loadProjects(append = false) {
  const page = await projectList(append ? projectCursor.value ?? undefined : undefined)
  projects.value = append ? [...projects.value, ...page.items] : page.items
  projectCursor.value = page.nextCursor
}

async function loadTasks(append = false) {
  const page = await taskList(append ? taskCursor.value ?? undefined : undefined)
  tasks.value = append ? [...tasks.value, ...page.items] : page.items
  taskCursor.value = page.nextCursor
}

async function act(operation: () => Promise<void>) {
  busy.value = true
  error.value = ''
  try {
    await operation()
  } catch (cause) {
    if (cause instanceof ApiError && cause.status === 401) {
      if (auth.sessionExpired) await router.replace({ name: 'login', query: { next: '/mypage' } })
    } else {
      error.value = '마이페이지 요청을 완료하지 못했어요. 다시 시도해 주세요.'
    }
  } finally {
    busy.value = false
  }
}

async function loadPage() {
  loading.value = true
  await act(async () => {
    member.value = (await currentMember()).nickname
    await Promise.all([loadProjects(), loadTasks()])
  })
  loading.value = false
}

onMounted(loadPage)
</script>

<template>
  <section class="dashboard">
    <div class="page-head">
      <div>
        <h1>마이페이지</h1>
        <p class="muted" v-if="member">{{ member }} 님</p>
      </div>
      <div v-if="member" class="section-heading">
        <RouterLink class="button-link" :to="{ name: 'profile' }">개발자 프로필</RouterLink>
        <RouterLink class="button-link" to="/account">회원정보</RouterLink>
      </div>
    </div>

    <p v-if="loading" role="status">프로젝트와 할 일을 불러오고 있어요.</p>
    <div v-if="error" class="page-error">
      <p role="alert" class="account-error">{{ error }}</p>
      <button class="button" type="button" :disabled="busy" @click="loadPage">다시 불러오기</button>
    </div>
    <div v-if="!loading && member" class="dashboard-columns">
      <section class="account-panel" aria-labelledby="projects-title">
        <div class="section-heading">
          <h2 id="projects-title">내 프로젝트</h2>
          <RouterLink class="text-link" v-if="projects.some(project => project.currentRevisionId)"
                      :to="{ name: 'projects' }">계약 변경·검수</RouterLink>
        </div>
        <p v-if="!projects.length && !error">아직 참여 중인 프로젝트가 없어요.</p>
        <ul v-else class="dashboard-list">
          <li v-for="project in projects" :key="project.workspaceId">
            <div class="section-heading"><strong>{{ project.title }}</strong><span>{{ sideLabel(project.mySide) }}</span></div>
            <p class="muted">프로젝트 #{{ project.workspaceId }} · {{ phaseName(project.phase) }}</p>
            <p v-if="project.nextAction && project.phase !== 'NEGOTIATION_CLOSED'">{{ project.nextAction.label }}</p>
            <RouterLink v-if="project.phase === 'NEGOTIATING'" :to="negotiationLink(project).to">
              {{ negotiationLink(project).text }}
            </RouterLink>
            <RouterLink v-if="project.currentRevisionId"
                        :to="{ name: 'projects', query: { workspace: project.workspaceId } }">계약 변경·검수 열기</RouterLink>
          </li>
        </ul>
        <button v-if="projectCursor" class="button" type="button" :disabled="busy"
                @click="act(() => loadProjects(true))">프로젝트 더 보기</button>
      </section>
      <section class="account-panel" aria-labelledby="tasks-title">
        <h2 id="tasks-title">내 할 일</h2>
        <p v-if="!tasks.length && !error">지금 확인할 할 일이 없어요.</p>
        <ul v-else class="dashboard-list">
          <li v-for="group in tasks" :key="group.scopeKind + ':' + group.scopeId">
            <div class="section-heading"><strong>{{ group.title }}</strong><span>{{ sideLabel(group.mySide) }}</span></div>
            <template v-if="group.myTasks.length">
              <p class="task-label">내가 할 일</p>
              <ul><li v-for="(task, index) in group.myTasks" :key="task.code + ':' + index">{{ task.label }}</li></ul>
            </template>
            <template v-if="group.waitingForOther.length">
              <p class="task-label">상대방 응답 대기</p>
              <ul><li v-for="(task, index) in group.waitingForOther" :key="task.code + ':' + index">{{ task.label }}</li></ul>
            </template>
          </li>
        </ul>
        <button v-if="taskCursor" class="button" type="button" :disabled="busy"
                @click="act(() => loadTasks(true))">할 일 더 보기</button>
      </section>
    </div>
  </section>
</template>

<style scoped>
.dashboard { width: 100%; overflow-wrap: anywhere; }
.section-heading { display: flex; align-items: center; justify-content: space-between; gap: .65rem; flex-wrap: wrap; }
.dashboard .page-head { flex-wrap: wrap; }
h1, h2, p { margin: 0; }
.dashboard-columns { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 340px), 1fr)); gap: 1rem; align-items: start; }
.dashboard-list { list-style: none; margin: 0; padding: 0; }
.dashboard-list > li { padding: .75rem 0; border-top: 1px solid var(--border); }
.dashboard-list > li > p { margin-top: .35rem; }
.dashboard-list > li > a { display: inline-block; margin-top: 8px; }
.dashboard-list ul { margin: .25rem 0; padding-inline-start: 1.25rem; }
.dashboard a { color: var(--blue-dark); font-weight: 650; }
.section-heading span, .task-label { color: var(--muted); font-size: .875rem; }
.page-error { margin-bottom: 1rem; }
</style>

<script setup lang="ts">
import { displayName, displayText } from "../display-label"
import HelpTip from '../HelpTip.vue'
import { computed, ref, watch } from 'vue'
import type { RouteLocationRaw } from 'vue-router'
import { ArrowRight, ClipboardCheck, CodeXml, FilePlus2 } from 'lucide-vue-next'
import { useAuthStore } from '../auth-store'
import { canStartTrade } from '../access'
import { myProjects, phaseName, type DashboardProject } from '../policy-api'
import { projectLink, taskRoute } from '../dashboard-links'
import { taskList, type DashboardAction } from '../change-api'
import TaskDeadline from '../TaskDeadline.vue'
const auth = useAuthStore()
const pending = ref(true)
const error = ref(false)
const hasMore = ref(false)
const ongoing = ref<DashboardProject[]>([])
const projectsError = ref(false)
let generation = 0
async function loadProjects(at: number) {
  projectsError.value = false
  ongoing.value = []
  try {
    let cursor: string | null = null
    do {
      const page: Awaited<ReturnType<typeof myProjects>> = await myProjects(false, cursor, side.value)
      if (at !== generation) return
      ongoing.value.push(...page.items.filter(p => !['NEGOTIATION_CLOSED','CLOSED_NORMAL','CLOSED_EARLY'].includes(p.phase)))
      if (cursor === page.nextCursor) break
      cursor = page.nextCursor
    } while (cursor && ongoing.value.length < 3)
  } catch { if (at === generation) projectsError.value = true }
}
const side = ref<'ALL'|'CLIENT'|'DEVELOPER'>('ALL')
const visibleTasks = computed(() => actions.value.filter(a => side.value === 'ALL' || a.side === side.value).slice(0,3))
const visibleProjects = computed(() => ongoing.value.filter(p => side.value === 'ALL' || p.mySide === side.value).slice(0,3))
const actions = ref<{ side: string; key: string; title: string; task: DashboardAction; to: RouteLocationRaw }[]>([])

async function loadActions(at = generation) {
  pending.value = true
  error.value = false
  try {
    actions.value = []
    let cursor: string | undefined
    do {
      const page = await taskList(cursor)
      if (at !== generation) return
      actions.value.push(...page.items.flatMap(group => group.myTasks.flatMap(task => {
        const to = taskRoute(group, task)
        return to ? [{
          key: [group.scopeKind, group.scopeId, task.code, task.targetId].join(':'),
          side: group.mySide, title: group.title,
          task, to,
        }] : []
      })))
      if (page.nextCursor === cursor) break
      cursor = page.nextCursor ?? undefined
    } while (cursor && visibleTasks.value.length < 3)
    hasMore.value = Boolean(cursor)
  } catch {
    if (at === generation) error.value = true
  } finally {
    if (at === generation) pending.value = false
  }
}

watch(side, () => {
  const at = ++generation
  void Promise.all([loadActions(at), loadProjects(at)])
}, { immediate:true })
</script>

<template>
  <template v-if="auth.member">
  <header class="page-head home-welcome"><div><h1>{{ displayName(auth.member.nickname) }}님의 대시보드</h1></div><RouterLink :to="{ name: 'my-projects' }" class="button-link">내 프로젝트 <ArrowRight :size="16" aria-hidden="true" /></RouterLink></header>
  <nav class="side-selector" aria-label="업무 구분">
    <button type="button" :aria-pressed="side === 'ALL'" @click="side='ALL'">전체</button>
    <button type="button" :aria-pressed="side === 'CLIENT'" @click="side='CLIENT'">의뢰인</button>
    <button type="button" :aria-pressed="side === 'DEVELOPER'" @click="side='DEVELOPER'">개발자</button>
  </nav>
  <div class="home-workflows" :class="{ single: side !== 'ALL' }">
    <section v-if="side !== 'DEVELOPER'" class="panel home-workflow">
      <div class="home-icon"><FilePlus2 :size="23" aria-hidden="true" /></div>
      <div>
        <h2><HelpTip label="개발 의뢰"><template #anchor>개발 의뢰</template>작업을 적고 공고를 올리거나 개발자를 직접 초대하세요.</HelpTip></h2>
      </div>
      <div class="home-actions">
        <RouterLink v-if="canStartTrade(auth.member)" :to="{ name: 'intake', query: { draft: 'new' } }" class="button-link primary">
          새 의뢰 작성 <ArrowRight :size="16" aria-hidden="true" />
        </RouterLink>
        <RouterLink :to="{ name: 'developer-directory' }" class="button-link">개발자 탐색</RouterLink>
        <RouterLink :to="{ name:'postings' }" class="button-link">내 공고·지원자</RouterLink>
      </div>
    </section>
    <section v-if="side !== 'CLIENT'" class="panel home-workflow">
      <div class="home-icon"><CodeXml :size="23" aria-hidden="true" /></div>
      <div>
        <h2><HelpTip label="프로젝트 지원"><template #anchor>프로젝트 지원</template>공고를 찾아 지원하고 내 지원서와 결과를 확인하세요.</HelpTip></h2>
      </div>
      <div class="home-actions">
        <RouterLink :to="{ name: 'recruitment' }" class="button-link">
          공고 탐색 <ArrowRight :size="16" aria-hidden="true" />
        </RouterLink>
        <RouterLink :to="{ name: 'applications' }" class="button-link">내 지원</RouterLink>
        <RouterLink :to="{ name:'support-requests', query: { box:'received' } }" class="button-link">받은 지원 요청</RouterLink>
      </div>
    </section>
  </div>
  <section class="panel home-tasks" aria-labelledby="home-tasks-title">
    <header class="section-heading">
      <h2 id="home-tasks-title"><ClipboardCheck :size="19" aria-hidden="true" /> 내 할 일</h2>
      <RouterLink :to="{ name: 'mypage' }" class="text-link">전체 할 일 보기</RouterLink>
    </header>
    <p v-if="pending" class="muted" role="status">할 일을 불러오는 중…</p>
    <div v-else-if="error" class="error">
      <p role="alert">할 일을 불러오지 못했어요.</p>
      <button type="button" @click="loadActions()">다시 불러오기</button>
    </div>
    <ul v-else-if="visibleTasks.length" class="home-task-list">
      <li v-for="action in visibleTasks" :key="action.key">
        <RouterLink :to="action.to">
          <span>
            <small class="task-project">{{ displayText(action.title) }}</small><strong>{{ action.task.label }}</strong>
            <TaskDeadline :task="action.task" />
          </span>
          <ArrowRight :size="16" aria-hidden="true" />
        </RouterLink>
      </li>
    </ul>
    <p v-else class="muted">{{ hasMore ? '나머지 할 일은 전체 목록에서 확인하세요.' : '지금 할 일이 없어요.' }}</p>
  </section>
  <section v-if="visibleProjects.length || projectsError" class="panel running-projects">
    <div class="section-heading"><h2>진행 중인 프로젝트</h2><RouterLink to="/my-projects" class="text-link">전체 보기</RouterLink></div>
    <p v-if="projectsError" class="muted">프로젝트를 불러오지 못했어요.</p>
    <RouterLink v-for="project in visibleProjects" :key="project.workspaceId" :to="projectLink(project)?.to ?? '/my-projects'" class="project-line">
      <span class="badge" :data-state="project.phase">{{ phaseName(project.phase) }}</span>
      <strong>{{ displayText(project.title) }}</strong><ArrowRight :size="16" />
    </RouterLink>
  </section>
  </template>
</template>

<style scoped>
.side-selector { display:flex; flex-wrap:wrap; gap:6px; margin-bottom:16px; }
.team-app .side-selector button { border-radius:24px; min-height:36px; padding:6px 17px; }
.team-app .side-selector button[aria-pressed=true] { background:var(--ink); color:var(--paper); }
.home-workflows.single { grid-template-columns:1fr; }
.home-welcome { padding-bottom: 10px; }
.home-workflows { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 16px; margin-bottom: 22px; }
.home-workflow { display: grid; gap: 14px; align-content: start; min-width: 0; margin-bottom: 0; }
.home-icon { display: grid; place-items: center; width: 43px; height: 43px; border-radius: 10px; }
.home-icon { color: var(--primary); background: var(--soft); }
.home-workflow .muted { margin-top: 5px; }
.home-actions { display: flex; gap: 9px 16px; align-items: center; flex-wrap: wrap; }
.home-tasks { display: grid; gap: 12px; }
.home-tasks h2 { display: flex; gap: 8px; align-items: center; }
.home-task-list { list-style: none; padding: 0; margin: 0; }
.home-task-list a { display: flex; justify-content: space-between; align-items: center; gap: 12px; border-top: 1px solid var(--border); padding: 18px 4px; line-height: 1.55; overflow-wrap: anywhere; }
.home-task-list a:hover { color: var(--blue-dark); }
.home-task-list small { display: block; margin-top: 6px; color: var(--muted); }
@media (max-width: 620px) {
  .home-workflows { grid-template-columns: 1fr; gap: 10px; }
  .home-workflow { grid-template-columns: auto minmax(0, 1fr); column-gap: 12px; }
  .home-actions { grid-column: 2; }
}
.running-projects { margin-top:24px; padding-block:24px 8px; }
.running-projects .section-heading { margin:0 0 20px; }
.running-projects h2 { margin:0; }
.running-projects .project-line { padding:21px 0; line-height:1.55; }
.running-projects .project-line strong { font-size:16px; overflow-wrap:anywhere; }
.project-line { display:grid; align-items:center; grid-template-columns:auto minmax(0,1fr) auto; gap:14px; padding:18px 0; border-top:1px solid var(--border); }

.home-task-list .task-project { display:block; font-size:14px; color:var(--muted); margin-bottom:6px; }
.home-task-list li a { padding-block:16px; }
@media(max-width:560px){.project-line { grid-template-columns:auto 1fr auto; }}
.home-task-list a > span { display:grid; gap:8px; }
.home-task-list a .task-project { margin:0; }
.home-task-list a strong { font-size:18px; }
.home-task-list a :deep(.task-due) { margin:0; font-size:14px; }
</style>

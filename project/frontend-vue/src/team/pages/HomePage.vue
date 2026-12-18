<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import type { RouteLocationRaw } from 'vue-router'
import { canStartTrade } from '../access'
import { taskList, type DashboardAction } from '../change-api'
import { projectLink, taskRoute } from '../dashboard-links'
import TaskDeadline from '../TaskDeadline.vue'
import { ArrowRight, ClipboardCheck, UsersRound, BookOpen, ClipboardList, MessagesSquare, Search, RefreshCw, UserRound, Archive, FolderOpen } from 'lucide-vue-next'
import ProjectOverviewCard from '../ProjectOverviewCard.vue'
import { useAuthStore } from '../auth-store'
import { errorMessage, myProjects, phaseName, setProjectArchive, type DashboardProject, type NegotiationResult } from '../policy-api'

const auth = useAuthStore()
const rows = ref<DashboardProject[]>([])
const cursor = ref<string | null>(null)
const archived = ref(false)
const side = ref('ALL')
const phases = ['NEGOTIATING', 'DEVELOPING', 'REVIEWING', 'REVIEW_ACCEPTED', 'CLOSED_NORMAL', 'CLOSED_EARLY', 'NEGOTIATION_CLOSED']
const initialPhase = useRoute().query.phase
const phase = ref(typeof initialPhase === 'string' && phases.includes(initialPhase) ? initialPhase : 'ALL')
const busy = ref(false)
const error = ref('')
const notice = ref('')
const loaded = ref(false)
const showWelcome = computed(() => loaded.value && !error.value && !archived.value
  && side.value === 'ALL' && phase.value === 'ALL' && !rows.value.length)

async function load(archive = archived.value, more = false, nextSide = side.value, nextPhase = phase.value) {
  if (busy.value) return
  busy.value = true
  error.value = notice.value = ''
  try {
    const page = await myProjects(archive, more ? cursor.value : null, nextSide, nextPhase)
    side.value = nextSide
    phase.value = nextPhase
    archived.value = archive
    rows.value = more ? [...rows.value, ...page.items] : page.items
    cursor.value = page.nextCursor
    loaded.value = true
  } catch (e) {
    error.value = errorMessage(e)
  } finally {
    busy.value = false
  }
}

async function filterBy(field: 'side' | 'phase', event: Event) {
  const select = event.target as HTMLSelectElement
  const value = select.value
  await load(archived.value, false, field === 'side' ? value : side.value, field === 'phase' ? value : phase.value)
  select.value = field === 'side' ? side.value : phase.value
}

async function move(project: DashboardProject) {
  if (busy.value) return
  busy.value = true
  error.value = notice.value = ''
  try {
    const result = await setProjectArchive(project.workspaceId, !project.archived)
    rows.value = rows.value.filter(row => row.workspaceId !== result.workspaceId)
    notice.value = result.archived ? '내 보관함으로 옮겼어요.' : '내 프로젝트로 복구했어요.'
    if (!rows.value.length && cursor.value) {
      const page = await myProjects(archived.value, cursor.value, side.value, phase.value)
      rows.value = page.items
      cursor.value = page.nextCursor
    }
  } catch (e) {
    error.value = errorMessage(e)
  } finally {
    busy.value = false
  }
}
async function closed(result: NegotiationResult) {
  const project = rows.value.find(item => item.workspaceId === result.workspaceId)
  if (project) Object.assign(project, { phase: result.phase, stateEpoch: result.stateEpoch, nextAction: null })
  if (phase.value === 'NEGOTIATING') {
    rows.value = rows.value.filter(row => row.workspaceId !== result.workspaceId)
    if (!rows.value.length && cursor.value) await load(false, true)
  }
  notice.value = result.postingStatus === 'OPEN' ? '협의를 종료하고 모집을 다시 열었어요.'
    : result.postingStatus === 'EXPIRED' ? '협의가 종료됐어요. 모집 기한이 지나 공고는 마감됐어요.'
    : '계약 협의를 종료했어요.'
}
const pending = ref(false)
const taskError = ref(false)
const hasMore = ref(false)
const actions = ref<{ key: string; title: string; task: DashboardAction; to: RouteLocationRaw }[]>([])

// The task feed and project cards are independent snapshots. A positive project
// action must remain visible when the feed has no links on its first page.
const visibleActions = computed(() => {
  if (actions.value.length) return actions.value
  return rows.value.flatMap(project => {
    const task = project.nextAction
    if (project.archived || !task?.canAct) return []
    const link = projectLink(project)
    return link ? [{ key: project.workspaceId, title: project.title, task, to: link.to }] : []
  }).slice(0, 3)
})
const incomplete = computed(() => hasMore.value || !!cursor.value || !!error.value
  || archived.value || phase.value !== 'ALL' || side.value !== 'ALL'
  || rows.value.some(project => !project.archived && project.nextAction?.canAct))

async function loadActions() {
  if (pending.value) return
  pending.value = true
  taskError.value = false
  try {
    const { items, nextCursor } = await taskList()
    actions.value = items.flatMap(group => group.myTasks.flatMap(task => {
      const to = taskRoute(group, task)
      return to ? [{
        key: [group.scopeKind, group.scopeId, task.code, task.targetId].join(':'),
        title: group.title,
        task,
        to,
      }] : []
    })).slice(0, 3)
    hasMore.value = Boolean(nextCursor) || items.some(group => group.myTasks.length > 0)
  } catch {
    taskError.value = true
  } finally {
    pending.value = false
  }
}

function refresh() {
  void load()
  void loadActions()
}
onMounted(refresh)
</script>

<template>
  <header class="home-heading">
    <h1>{{ auth.member?.nickname }}님의 작업</h1>
    <button :disabled="busy || pending" @click="refresh"><RefreshCw :size="16" aria-hidden="true"/>새로고침</button>
    <p class="muted">{{ showWelcome ? '웹사이트를 의뢰하거나 개발자로 참여할 수 있어요.' : '함께하는 프로젝트와 다음 할 일을 확인하세요.' }}</p>
  </header>
  <nav v-if="showWelcome && canStartTrade(auth.member)" class="welcome" aria-label="작업 바로가기">
    <RouterLink :to="{ name: 'intake', query: { draft: 'new' } }" class="start-request">
      <MessagesSquare :size="24" aria-hidden="true" />
      <strong>웹사이트를 만들고 싶어요</strong>
      <span>필요한 기능을 평소 말투로 적어 보세요. 초안을 저장하면 AI와 함께 정리할 수 있어요.</span>
      <b>의뢰 작성과 초대 <ArrowRight :size="18" aria-hidden="true" /></b>
    </RouterLink>
    <RouterLink to="/profile">
      <UserRound :size="24" aria-hidden="true" />
      <strong>개발자로 일하고 싶어요</strong>
      <span>기술과 프로젝트 경험을 등록하고 의뢰인에게 보여 줄 정보를 선택하세요.</span>
      <b>개발자 프로필 작성 <ArrowRight :size="18" aria-hidden="true" /></b>
    </RouterLink>
  </nav>
  <nav v-else-if="loaded" class="shortcuts" aria-label="작업 바로가기">
    <RouterLink v-if="canStartTrade(auth.member)" :to="{ name: 'intake', query: { draft: 'new' } }"><MessagesSquare aria-hidden="true" />새 의뢰 작성<ArrowRight :size="16" aria-hidden="true"/></RouterLink>
    <RouterLink v-else to="/intake"><MessagesSquare aria-hidden="true" />기존 의뢰 확인<ArrowRight :size="16" aria-hidden="true"/></RouterLink>
    <RouterLink to="/recruitment"><Search aria-hidden="true" />모집 공고 찾기<ArrowRight :size="16" aria-hidden="true"/></RouterLink>
    <RouterLink to="/profile"><UserRound aria-hidden="true" />개발자 프로필<ArrowRight :size="16" aria-hidden="true"/></RouterLink>
    <RouterLink to="/mypage"><ClipboardList aria-hidden="true"/>내 할 일과 상대방 응답<ArrowRight :size="16" aria-hidden="true"/></RouterLink>
  </nav>
  <nav class="more-links" aria-label="프로젝트와 개발자 찾기">
    <RouterLink to="/my-projects" class="text-link"><FolderOpen :size="17" aria-hidden="true" />내 프로젝트 전체 보기</RouterLink>
    <RouterLink to="/developers" class="text-link"><UsersRound :size="17" aria-hidden="true" />개발자 탐색</RouterLink>
    <RouterLink to="/applications" class="text-link"><ClipboardList :size="17" aria-hidden="true" />내 지원</RouterLink>
    <RouterLink to="/reference-projects" class="text-link"><BookOpen :size="17" aria-hidden="true" />과거 사업 참고 사례</RouterLink>
  </nav>
  <section class="panel home-tasks" aria-labelledby="home-tasks-title">
    <header class="section-heading">
      <h2 id="home-tasks-title"><ClipboardCheck :size="19" aria-hidden="true" /> 내 할 일</h2>
      <RouterLink :to="{ name: 'mypage' }" class="text-link">전체 할 일 보기</RouterLink>
    </header>
    <p v-if="pending || (busy && !loaded)" class="muted" role="status">할 일을 불러오는 중…</p>
    <div v-else-if="taskError" class="error">
      <p role="alert">할 일을 불러오지 못했어요.</p>
      <button type="button" @click="loadActions">다시 불러오기</button>
    </div>
    <ul v-else-if="visibleActions.length" class="home-task-list">
      <li v-for="action in visibleActions" :key="action.key">
        <RouterLink :to="action.to">
          <span>
            <strong>{{ action.task.label }}</strong><small>{{ action.title }}</small>
            <TaskDeadline :task="action.task" review-only />
          </span>
          <ArrowRight :size="16" aria-hidden="true" />
        </RouterLink>
      </li>
    </ul>
    <p v-else class="muted">{{ incomplete ? '전체 할 일 보기에서 다른 프로젝트와 남은 업무를 확인해 주세요.' : '지금 바로 처리할 일이 없어요.' }}</p>
  </section>
  <div class="project-filter" role="group" aria-label="프로젝트 목록 선택">
    <button :aria-pressed="!archived" :disabled="busy" @click="load(false)"><FolderOpen :size="18" aria-hidden="true"/>내 프로젝트</button>
    <button :aria-pressed="archived" :disabled="busy" @click="load(true)"><Archive :size="16" aria-hidden="true"/>보관함</button>
    <template v-if="!showWelcome">
      <label>참여 역할
        <select :value="side" :disabled="busy" @change="filterBy('side', $event)">
          <option value="ALL">전체 역할</option>
          <option value="CLIENT">의뢰인</option>
          <option value="DEVELOPER">개발자</option>
        </select>
      </label>
      <label>진행 상태
        <select :value="phase" :disabled="busy" @change="filterBy('phase', $event)">
          <option value="ALL">전체 상태</option>
          <option v-for="value in phases" :key="value" :value="value">{{ phaseName(value) }}</option>
        </select>
      </label>
    </template>
    <button v-if="side !== 'ALL' || phase !== 'ALL'" :disabled="busy" @click="load(archived, false, 'ALL', 'ALL')">필터 초기화</button>
  </div>
  <p v-if="archived" class="muted">보관해도 상대방의 목록과 두 사람의 할 일은 그대로 유지돼요.</p>
  <p v-if="error" role="alert" class="error">{{ error }} <button type="button" :disabled="busy" @click="load()">다시 불러오기</button></p>
  <p role="status">{{ busy ? '내 작업을 확인하는 중…' : notice }}</p>
  <section v-if="showWelcome" class="empty-projects">
    <h2>목록에 프로젝트가 없어요</h2>
    <p class="muted">개발자 선정이 끝나고 계약 협의를 시작하면 여기에 표시돼요.</p>
    <div>
      <RouterLink to="/postings" class="text-link">내 공고 보기</RouterLink>
      <RouterLink to="/recruitment" class="text-link">모집 공고 찾기</RouterLink>
      <RouterLink to="/mypage" class="text-link">내 할 일과 상대방 응답</RouterLink>
    </div>
  </section>
  <section v-else-if="!busy && !error && !rows.length" class="panel empty">
    <h2 v-if="side !== 'ALL' || phase !== 'ALL'">선택한 조건에 맞는 프로젝트가 없어요</h2>
    <h2 v-else>{{ archived ? '보관한 프로젝트가 없어요' : '목록에 프로젝트가 없어요' }}</h2>
    <p v-if="side !== 'ALL' || phase !== 'ALL'" class="muted">참여 역할과 진행 상태를 바꾸거나 필터를 초기화해 보세요.</p>
    <p v-else class="muted">{{ archived ? '내 프로젝트에서 보관한 항목이 여기에 표시돼요.' : '보관함이나 등록한 공고를 확인해 보세요.' }}</p>
    <RouterLink v-if="!archived" to="/postings" class="text-link">내 공고 보기</RouterLink>
  </section>
  <div class="gallery-grid">
    <ProjectOverviewCard v-for="project in rows" :key="project.workspaceId" :project="project"
      :busy="busy" @move="move" @closed="closed" />
  </div>
  <button v-if="cursor" :disabled="busy" @click="load(archived, true)">프로젝트 더 보기</button>
</template>

<style scoped>
.home-tasks { display: grid; gap: 12px; }
.home-tasks h2 { display: flex; gap: 8px; align-items: center; }
.home-task-list { list-style: none; padding: 0; margin: 0; }
.home-task-list a { display: flex; justify-content: space-between; align-items: center; gap: 12px; border-top: 1px solid var(--border); padding: 10px 3px; overflow-wrap: anywhere; }
.home-task-list a:hover { color: var(--blue-dark); }
.home-task-list small { display: block; }
.more-links { display:flex; align-items:center; flex-wrap:wrap; gap:0 22px; margin:-12px 0 18px; }
.more-links .text-link { display:inline-flex; gap:6px; align-items:center; min-height:44px; }
.home-task-list a { min-height:44px; }
.home-task-list a > svg { flex-shrink:0; }
.home-tasks .section-heading { display:flex; align-items:center; flex-wrap:wrap; gap:8px; justify-content:space-between; }
.home-heading { display: grid; grid-template-columns: minmax(0,1fr) auto; align-items: center; gap: 6px 12px; margin-bottom: 24px; }
.home-heading h1 { overflow-wrap: anywhere; text-wrap: balance; }
.home-heading p { grid-column: 1/-1; }
.home-heading button { min-height: 44px; }
.welcome { display: grid; grid-template-columns: repeat(2, minmax(0,1fr)); gap: 16px; margin: 0 0 28px; }
.welcome a {
  display: grid; grid-template-rows: auto auto 1fr auto; justify-items: start; gap: 10px;
  padding: clamp(18px,2.4vw,32px); border: 1px solid var(--line); border-radius: 13px; background: #fff;
}
.welcome .start-request { border-color: #b5caf5; }
.welcome a:hover { border-color: var(--blue); }
.welcome a > svg { color: var(--blue); margin-bottom: 4px; }
.welcome strong { font-size: clamp(18px,1.6vw,22px); line-height: 1.4; text-wrap: balance; }
.welcome span { max-width: 39ch; color: var(--muted); font-size: 15px; line-height: 1.65; text-wrap: pretty; }
.welcome b { display: inline-flex; align-items: center; gap: 8px; color: var(--blue); margin-top: 6px; font-size: 15px; }
.welcome .start-request b { padding: 10px 14px; border-radius: 8px; background: var(--blue); color: white; }
.empty-projects { border-top: 1px solid var(--line); padding: 20px 0; }
.empty-projects p { margin-top: 6px; }
.empty-projects > div { display: flex; gap: 0 18px; flex-wrap: wrap; margin-top: 7px; }
.empty-projects .text-link { display: inline-flex; align-items: center; min-height: 44px; }

.shortcuts { display:grid; grid-template-columns: repeat(4,minmax(0,1fr)); gap: 12px; margin: 0 0 32px; }
.shortcuts a { display:flex; align-items:center; gap:12px; font-weight:680; background:white; padding:16px; border-radius:12px; border:1px solid var(--line); }
.shortcuts a:hover { border-color:#9ab4ea; color:var(--blue-dark); }
.shortcuts a svg:first-child { color:var(--blue); padding:9px; width:39px; height:39px; border-radius:10px; background:var(--blue-light); }
.shortcuts a svg:last-child { margin-left:auto; color:var(--muted); }
.project-filter { display:flex; align-items:center; flex-wrap:wrap; gap:10px; margin-bottom:16px; }
.project-filter label { display:flex; align-items:center; flex-direction:row; gap:8px; font-weight:500; color:var(--muted); }
.project-filter label:first-of-type { margin-left:auto; }
.project-filter select { width:auto; padding:9px; font-size:14px; }
.project-filter button[aria-pressed=true] { background:#eaf0ff; color:var(--blue-dark); border-color:var(--blue); box-shadow:inset 0 -2px 0 var(--blue); }
.gallery-grid { margin-block: 16px; }
@media (max-width: 950px) { .shortcuts { grid-template-columns:repeat(2,minmax(0,1fr)); } }
@media (max-width: 710px) {
  .home-heading { margin-bottom: 18px; }
  .home-heading button { padding-inline: 11px; }
  .welcome { grid-template-columns: minmax(0,1fr); gap: 12px; margin-bottom: 20px; }
  .welcome a { grid-template: auto auto auto / 24px minmax(0,1fr); gap: 8px 10px; align-items: center; }
  .welcome a > svg { margin-bottom: 0; }
  .welcome span, .welcome b { grid-column: 1/-1; max-width: none; }
  .project-filter button { min-height: 44px; }
  .project-filter label { flex-direction:column; align-items:start; width:calc(50% - 6px); }
  .project-filter label:first-of-type { margin:0; }
  .project-filter select { width:100%; }
  .shortcuts { gap:8px; margin-bottom:22px; }
  .shortcuts a { gap:8px; font-size:14px; padding:12px 10px; }
  .shortcuts a svg:first-child {width:28px; height:28px; padding:5px;}
  .shortcuts a svg:last-child { display:none; }
  .shortcuts a svg:first-child { flex-shrink: 0; }
}
@media (max-width: 370px) {
  .home-heading h1 { font-size: 21px; }
  .shortcuts a { padding: 10px 7px; gap: 6px; text-wrap: balance; }
}
</style>

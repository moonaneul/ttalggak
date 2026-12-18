<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { FolderOpen, Plus } from 'lucide-vue-next'
import ProjectOverviewCard from '../ProjectOverviewCard.vue'
import { useAuthStore } from '../auth-store'
import { canStartTrade } from '../access'
import { errorMessage, myProjects, phaseName, setProjectArchive, type DashboardProject, type NegotiationResult } from '../policy-api'

const auth = useAuthStore()
const rows = ref<DashboardProject[]>([])
const cursor = ref<string | null>(null)
const route = useRoute()
const router = useRouter()
const archived = route.query.archive === 'only'
const side = route.query.side === 'CLIENT' || route.query.side === 'DEVELOPER' ? route.query.side : 'ALL'
const phases = ['NEGOTIATING', 'DEVELOPING', 'REVIEWING', 'REVIEW_ACCEPTED', 'CLOSED_NORMAL', 'CLOSED_EARLY', 'NEGOTIATION_CLOSED']
const initialPhase = route.query.phase
const phase = typeof initialPhase === 'string' && phases.includes(initialPhase) ? initialPhase : 'ALL'
const busy = ref(false)
const error = ref('')
const notice = ref('')

async function load(more = false) {
  if (busy.value) return
  busy.value = true
  error.value = notice.value = ''
  try {
    const page = await myProjects(archived, more ? cursor.value : null, side, phase)
    rows.value = more ? [...rows.value, ...page.items] : page.items
    cursor.value = page.nextCursor
  } catch (e) {
    error.value = errorMessage(e)
  } finally {
    busy.value = false
  }
}

function filterBy(archive: boolean, nextSide: string = side, nextPhase = phase) {
  if (busy.value) return
  if (archive === archived && side === nextSide && phase === nextPhase) return load()
  return router.push({ name: 'my-projects', query: {
    archive: archive ? 'only' : undefined,
    side: nextSide === 'ALL' ? undefined : nextSide,
    phase: nextPhase === 'ALL' ? undefined : nextPhase,
  } })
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
      const page = await myProjects(archived, cursor.value, side, phase)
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
  if (phase === 'NEGOTIATING') {
    rows.value = rows.value.filter(row => row.workspaceId !== result.workspaceId)
    if (!rows.value.length && cursor.value) await load(true)
  }
  notice.value = result.postingStatus === 'OPEN' ? '협의를 종료하고 모집을 다시 열었어요.'
    : result.postingStatus === 'EXPIRED' ? '협의가 종료됐어요. 모집 기한이 지나 공고는 마감됐어요.'
    : '계약 협의를 종료했어요.'
}
onMounted(() => load())
</script>

<template>
  <div class="page-head">
    <h1>내 프로젝트</h1>
    <RouterLink v-if="canStartTrade(auth.member)" :to="{ name: 'intake', query: { draft: 'new' } }" class="button-link primary">
      <Plus :size="17" aria-hidden="true" /> 의뢰 작성
    </RouterLink>
  </div>
  <div class="project-filter" role="group" aria-label="프로젝트 목록 선택">
    <button :aria-pressed="!archived" :disabled="busy" @click="filterBy(false)">참여 프로젝트</button>
    <button :aria-pressed="archived" :disabled="busy" @click="filterBy(true)">보관함</button>
    <label>참여 역할
      <select :value="side" :disabled="busy" @change="filterBy(archived, ($event.target as HTMLSelectElement).value)">
        <option value="ALL">전체 역할</option>
        <option value="CLIENT">의뢰인</option>
        <option value="DEVELOPER">개발자</option>
      </select>
    </label>
    <label>진행 상태
      <select :value="phase" :disabled="busy" @change="filterBy(archived, side, ($event.target as HTMLSelectElement).value)">
        <option value="ALL">전체 상태</option>
        <option v-for="value in phases" :key="value" :value="value">{{ phaseName(value) }}</option>
      </select>
    </label>
    <button v-if="side !== 'ALL' || phase !== 'ALL'" :disabled="busy" @click="filterBy(archived, 'ALL', 'ALL')">필터 초기화</button>
  </div>
  <p v-if="archived" class="muted">보관해도 상대방의 목록과 두 사람의 할 일은 그대로 유지돼요.</p>
  <p v-if="error" role="alert" class="error">{{ error }} <button type="button" :disabled="busy" @click="load()">다시 불러오기</button></p>
  <p v-if="busy || notice" role="status" class="list-status">{{ busy ? '프로젝트를 불러오는 중…' : notice }}</p>
  <section v-if="!busy && !error && !rows.length" class="panel empty">
    <FolderOpen :size="28" aria-hidden="true" />
    <h2 v-if="side !== 'ALL' || phase !== 'ALL'">선택한 조건에 맞는 프로젝트가 없어요</h2>
    <h2 v-else>{{ archived ? '보관한 프로젝트가 없어요' : '아직 참여 중인 프로젝트가 없어요' }}</h2>
    <p v-if="side !== 'ALL' || phase !== 'ALL'" class="muted">참여 역할과 진행 상태를 바꾸거나 필터를 초기화해 보세요.</p>
    <p v-else class="muted">{{ archived ? '내 프로젝트에서 보관한 항목이 여기에 표시돼요.' : '계약 협의를 시작하면 이곳에서 진행 상황을 확인할 수 있어요.' }}</p>
    <RouterLink v-if="!archived && side === 'ALL' && phase === 'ALL'" to="/recruitment" class="button-link">공고 탐색</RouterLink>
  </section>
  <div v-if="rows.length" class="gallery-grid">
    <ProjectOverviewCard v-for="project in rows" :key="project.workspaceId" :project="project"
      :busy="busy" @move="move" @closed="closed" />
  </div>
  <button v-if="cursor" :disabled="busy" @click="load(true)">프로젝트 더 보기</button>
</template>

<style scoped>
.project-filter label { display: flex; align-items: center; flex-direction: row; gap: 8px; font-weight: 500; color: var(--muted); }
.project-filter label:first-of-type { margin-left: auto; }
.project-filter button[aria-pressed=true] { background:#eaf0ff; color:var(--blue-dark); border-color:var(--blue); box-shadow:inset 0 -2px 0 var(--blue); }
.project-filter select { width: auto; padding: 8px; border: 1px solid var(--border); border-radius: 8px; background: white; font: inherit; }
.project-filter { display: flex; align-items: center; flex-wrap: wrap; gap: 8px; margin-bottom: 18px; }
.list-status { margin-block: 12px; }
.gallery-grid { margin-block: 16px; }
@media (max-width: 760px) {
  .project-filter label { flex-direction: column; align-items: flex-start; width: calc(50% - 4px); }
  .project-filter label:first-of-type { margin: 0; }
  .project-filter select { width: 100%; }
}
</style>

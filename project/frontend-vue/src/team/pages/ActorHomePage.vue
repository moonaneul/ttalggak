<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import ProjectOverviewCard from '../ProjectOverviewCard.vue'
import TaskList from '../TaskList.vue'
import { useAuthStore } from '../auth-store'
import { canStartTrade } from '../access'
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
onMounted(() => load())
</script>

<template>
  <header class="page-head home-heading">
    <h1>내 작업</h1>
    <div class="actions">
      <RouterLink v-if="canStartTrade(auth.member)" :to="{ name: 'intake' }" class="button-link primary">의뢰 작성</RouterLink>
      <RouterLink :to="{ name: 'recruitment' }" class="button-link">공고 탐색</RouterLink>
    </div>
  </header>

  <TaskList :projects="rows" />

  <section class="project-list" aria-labelledby="projects-title">
    <header class="project-heading">
      <h2 id="projects-title">참여 프로젝트</h2>
      <button type="button" :disabled="busy" @click="load()">목록 새로고침</button>
    </header>
    <div class="project-filter" role="group" aria-label="프로젝트 목록 선택">
      <button type="button" :aria-pressed="!archived" :disabled="busy" @click="load(false)">진행 및 완료</button>
      <button type="button" :aria-pressed="archived" :disabled="busy" @click="load(true)">보관함</button>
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
      <button v-if="side !== 'ALL' || phase !== 'ALL'" type="button" :disabled="busy"
        @click="load(archived, false, 'ALL', 'ALL')">필터 초기화</button>
    </div>
    <p v-if="error" role="alert" class="error">{{ error }}</p>
    <p v-if="busy || notice" role="status">{{ busy ? '프로젝트를 불러오는 중…' : notice }}</p>
    <p v-else-if="!error && !rows.length" class="panel empty">{{ side !== 'ALL' || phase !== 'ALL'
      ? '조건에 맞는 프로젝트가 없어요.'
      : archived ? '보관한 프로젝트가 없어요.' : '참여 중인 프로젝트가 없어요.' }}</p>
    <div class="gallery-grid">
      <ProjectOverviewCard v-for="project in rows" :key="project.workspaceId" :project="project"
        :busy="busy" @move="move" @closed="closed" />
    </div>
    <button v-if="cursor" type="button" :disabled="busy" @click="load(archived, true)">프로젝트 더 보기</button>
  </section>
</template>

<style scoped>
.home-heading .actions { flex-shrink: 1; }
.project-list { display: grid; gap: 14px; margin-top: 28px; }
.project-heading, .project-filter { display: flex; align-items: center; flex-wrap: wrap; gap: 10px; }
.project-heading { justify-content: space-between; }
.project-filter label { flex-direction: row; align-items: center; gap: 6px; }
.project-filter select { width: auto; min-height: 42px; padding: 8px; }
.project-filter button[aria-pressed="true"] { background: #eaf0ff; color: #1743b5; border-color: #b8c8ef; }
</style>

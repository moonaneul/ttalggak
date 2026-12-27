<script setup lang="ts">
import HelpTip from '../HelpTip.vue'
import { onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import { FolderOpen, Plus } from 'lucide-vue-next'
import ProjectOverviewCard from '../ProjectOverviewCard.vue'
import { useAuthStore } from '../auth-store'
import { canStartTrade } from '../access'
import { errorMessage, myProjects, phaseName, setProjectArchive, type DashboardProject, type NegotiationResult } from '../policy-api'

const auth = useAuthStore()
const rows = ref<DashboardProject[]>([])
const cursor = ref<string | null>(null)
const route = useRoute()
const archived = ref(route.query.archive === 'only')
const side = ref('ALL')
const phases = ['NEGOTIATING', 'DEVELOPING', 'REVIEWING', 'REVIEW_ACCEPTED', 'CLOSED_NORMAL', 'CLOSED_EARLY', 'NEGOTIATION_CLOSED']
const initialPhase = route.query.phase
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
    notice.value = result.archived ? '내 목록에서 숨겼어요.' : '내 프로젝트로 복구했어요.'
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
  notice.value = result.postingStatus === 'OPEN' ? '계약 협의를 끝내고 모집을 다시 시작했어요.'
    : result.postingStatus === 'EXPIRED' ? '계약 협의를 끝냈어요. 모집 기한이 지나 공고는 마감했어요.'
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
    <button :aria-pressed="!archived" :disabled="busy" @click="load(false)">참여 프로젝트</button>
    <HelpTip label="숨긴 프로젝트">
      <template #anchor="{ id }">
        <button :aria-pressed="archived" :aria-describedby="id" :disabled="busy" @click="load(true)">숨긴 프로젝트</button>
      </template>
      숨긴 프로젝트를 복구하면 내 목록에 다시 보여요. 상대방의 목록은 그대로예요.
    </HelpTip>
    <label>
      <select aria-label="참여 역할" :value="side" :disabled="busy" @change="filterBy('side', $event)">
        <option value="ALL">전체 역할</option>
        <option value="CLIENT">의뢰인</option>
        <option value="DEVELOPER">개발자</option>
      </select>
    </label>
    <label>
      <select aria-label="진행 상태" :value="phase" :disabled="busy" @change="filterBy('phase', $event)">
        <option value="ALL">전체 상태</option>
        <option v-for="value in phases" :key="value" :value="value">{{ phaseName(value) }}</option>
      </select>
    </label>
    <button v-if="side !== 'ALL' || phase !== 'ALL'" :disabled="busy" @click="load(archived, false, 'ALL', 'ALL')">필터 초기화</button>
  </div>
  <p v-if="error" role="alert" class="error">{{ error }}</p>
  <p v-if="busy || notice" role="status" class="list-status">{{ busy ? '프로젝트를 불러오는 중…' : notice }}</p>
  <section v-if="!busy && !error && !rows.length" class="panel empty">
    <FolderOpen :size="28" aria-hidden="true" />
    <h2 v-if="side !== 'ALL' || phase !== 'ALL'">선택한 조건에 맞는 프로젝트가 없어요</h2>
    <h2 v-else>{{ archived ? '숨긴 프로젝트가 없어요' : '아직 참여 중인 프로젝트가 없어요' }}</h2>
    <RouterLink v-if="!archived && side === 'ALL' && phase === 'ALL'" to="/recruitment" class="button-link">공고 탐색</RouterLink>
  </section>
  <div v-if="rows.length" class="gallery-grid">
    <ProjectOverviewCard v-for="project in rows" :key="project.workspaceId" :project="project"
      :busy="busy" @move="move" @closed="closed" />
  </div>
  <button v-if="cursor" :disabled="busy" @click="load(archived, true)">프로젝트 더 보기</button>
</template>

<style scoped>
.project-filter label { display: flex; align-items: center; gap: 6px; font-size: .9rem; }
.project-filter select { min-width:118px; width: auto; padding: 8px; border: 1px solid var(--border); border-radius: 8px; background: white; font: inherit; }
.project-filter { display: flex; align-items: center; flex-wrap: wrap; gap: 8px; margin-bottom: 18px; }
.list-status { margin-block: 12px; }
.gallery-grid { margin-block: 16px; }
.project-filter label:first-of-type { margin-left:auto; }
@media (max-width:700px) {
  .project-filter { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); }
  .project-filter .hint-wrap { width:100%; }
  .project-filter .hint-wrap > button { flex:1; }
  .project-filter label:first-of-type { margin-left:0; }
  .project-filter label, .project-filter label select { min-width:0; width:100%; }
  .project-filter > button:last-child { grid-column:1/-1; }
}
</style>

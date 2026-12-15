<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import { ArrowRight, ClipboardList, MessagesSquare, Search, RefreshCw, UserRound, Archive, FolderOpen } from 'lucide-vue-next'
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
  <div class="page-head">
    <div>
      <p class="eyebrow">내 작업</p>
      <h1>{{ auth.member?.nickname }}님의 작업</h1>
      <p class="muted">함께하는 프로젝트와 다음 할 일을 확인하세요.</p>
    </div>
    <button :disabled="busy" @click="load()"><RefreshCw :size="15" aria-hidden="true"/>새로고침</button>
  </div>
  <nav class="shortcuts" aria-label="작업 바로가기">
    <RouterLink to="/intake"><MessagesSquare aria-hidden="true" />의뢰 작성과 초대<ArrowRight :size="16" aria-hidden="true"/></RouterLink>
    <RouterLink to="/recruitment"><Search aria-hidden="true" />모집 공고 찾기<ArrowRight :size="16" aria-hidden="true"/></RouterLink>
    <RouterLink to="/profile"><UserRound aria-hidden="true" />개발자 프로필<ArrowRight :size="16" aria-hidden="true"/></RouterLink>
    <RouterLink to="/mypage"><ClipboardList aria-hidden="true"/>내 할 일과 상대방 응답<ArrowRight :size="16" aria-hidden="true"/></RouterLink>
  </nav>
  <div class="project-filter" role="group" aria-label="프로젝트 목록 선택">
    <button :aria-pressed="!archived" :disabled="busy" @click="load(false)"><FolderOpen :size="17" aria-hidden="true"/>내 프로젝트</button>
    <button :aria-pressed="archived" :disabled="busy" @click="load(true)"><Archive :size="16" aria-hidden="true"/>보관함</button>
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
    <button v-if="side !== 'ALL' || phase !== 'ALL'" :disabled="busy" @click="load(archived, false, 'ALL', 'ALL')">필터 초기화</button>
  </div>
  <p v-if="archived" class="muted">보관해도 상대방의 목록과 두 사람의 할 일은 그대로 유지돼요.</p>
  <p v-if="error" role="alert" class="error">{{ error }}</p>
  <p role="status">{{ busy ? '내 작업을 확인하는 중…' : notice }}</p>
  <section v-if="!busy && !error && !rows.length" class="panel empty">
    <h2 v-if="side !== 'ALL' || phase !== 'ALL'">선택한 조건에 맞는 프로젝트가 없어요</h2>
    <h2 v-else>{{ archived ? '보관한 프로젝트가 없어요' : '목록에 프로젝트가 없어요' }}</h2>
    <p class="muted">{{ archived ? '내 프로젝트에서 보관한 항목이 여기에 표시돼요.' : '보관함이나 등록한 공고를 확인해 보세요.' }}</p>
    <RouterLink v-if="!archived" to="/postings" class="text-link">내 공고 보기</RouterLink>
  </section>
  <div class="gallery-grid">
    <ProjectOverviewCard v-for="project in rows" :key="project.workspaceId" :project="project"
      :busy="busy" @move="move" @closed="closed" />
  </div>
  <button v-if="cursor" :disabled="busy" @click="load(archived, true)">프로젝트 더 보기</button>
</template>

<style scoped>
.shortcuts { display:grid; grid-template-columns: repeat(4,minmax(0,1fr)); gap: 12px; margin: 0 0 32px; }
.shortcuts a { display:flex; align-items:center; gap:12px; font-weight:680; background:white; padding:16px; border-radius:12px; border:1px solid var(--line); }
.shortcuts a:hover { border-color:#9ab4ea; color:var(--blue-dark); }
.shortcuts a svg:first-child { color:var(--blue); padding:9px; width:39px; height:39px; border-radius:10px; background:var(--blue-light); }
.shortcuts a svg:last-child { margin-left:auto; color:#6d82a1; }
.project-filter { display:flex; align-items:center; flex-wrap:wrap; gap:10px; margin-bottom:16px; }
.project-filter label { display:flex; align-items:center; flex-direction:row; gap:8px; font-weight:500; color:var(--muted); }
.project-filter label:first-of-type { margin-left:auto; }
.project-filter select { width:auto; padding:9px; font-size:14px; }
.project-filter button[aria-pressed=true] { background:#eaf0ff; color:var(--blue-dark); border-color:#bacdf8; }
.gallery-grid { margin-block: 16px; }
@media (max-width: 950px) { .shortcuts { grid-template-columns:1fr 1fr; } }
@media (max-width: 710px) {
  .project-filter label { flex-direction:column; align-items:start; width:calc(50% - 6px); }
  .project-filter label:first-of-type { margin:0; }
  .project-filter select { width:100%; }
  .shortcuts { gap:8px; margin-bottom:22px; }
  .shortcuts a { gap:8px; font-size:14px; padding:12px 10px; }
  .shortcuts a svg:first-child {width:28px; height:28px; padding:5px;}
  .shortcuts a svg:last-child { display:none; }
}
</style>

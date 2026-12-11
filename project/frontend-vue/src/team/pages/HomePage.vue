<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import PublicFeedback from '../PublicFeedback.vue'
import FeedbackPanel from '../FeedbackPanel.vue'
import WorkspaceHistory from '../WorkspaceHistory.vue'
import NegotiationClose from '../NegotiationClose.vue'
import { useAuthStore } from '../auth-store'
import { errorMessage, myProjects, negotiationLink, phaseName, setProjectArchive, type DashboardProject, type NegotiationResult } from '../policy-api'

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
      <p class="eyebrow">오늘의 딸깍</p>
      <h1>{{ auth.member?.nickname }}님의 작업</h1>
      <p class="muted">함께하는 프로젝트와 다음 할 일을 확인하세요.</p>
    </div>
    <button :disabled="busy" @click="load()">새로고침</button>
  </div>
  <nav class="shortcuts" aria-label="작업 바로가기">
    <RouterLink to="/intake">의뢰 작성과 초대</RouterLink>
    <RouterLink to="/recruitment">모집 공고 찾기</RouterLink>
    <RouterLink to="/profile">개발자 프로필</RouterLink>
    <RouterLink to="/mypage">내 할 일과 상대방 응답</RouterLink>
  </nav>
  <div class="project-filter" role="group" aria-label="프로젝트 목록 선택">
    <button :aria-pressed="!archived" :disabled="busy" @click="load(false)">내 프로젝트</button>
    <button :aria-pressed="archived" :disabled="busy" @click="load(true)">보관함</button>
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
  <p class="muted">보관해도 상대방의 목록과 두 사람의 할 일은 그대로 유지돼요.</p>
  <p v-if="error" role="alert" class="error">{{ error }}</p>
  <p role="status">{{ busy ? '내 작업을 확인하는 중…' : notice }}</p>
  <section v-if="!busy && !error && !rows.length" class="panel empty">
    <h2 v-if="side !== 'ALL' || phase !== 'ALL'">선택한 조건에 맞는 프로젝트가 없어요</h2>
    <h2 v-else>{{ archived ? '보관한 프로젝트가 없어요' : '목록에 프로젝트가 없어요' }}</h2>
    <p class="muted">{{ archived ? '내 프로젝트에서 보관한 항목이 여기에 표시돼요.' : '보관함이나 등록한 공고를 확인해 보세요.' }}</p>
    <RouterLink v-if="!archived" to="/postings" class="text-link">내 공고 보기</RouterLink>
  </section>
  <div class="card-grid">
    <article v-for="project in rows" :key="project.workspaceId" class="panel">
      <span class="badge">{{ phaseName(project.phase) }}</span>
      <h2>{{ project.title }}</h2>
      <p class="muted">{{ project.mySide === 'CLIENT' ? '의뢰인으로 참여' : '개발자로 참여' }} · {{ project.counterpartNickname }}</p>
      <p class="muted">{{ project.entryRoute === 'DIRECT_INVITATION' ? '직접 초대' : '공개 모집' }}</p>
      <p v-if="project.currentRevisionId" class="contract-summary">
        계약 {{ project.contractVersion }}차
        <span v-if="project.agreedAmountWon != null">{{ project.agreedAmountWon.toLocaleString('ko-KR') }}원</span>
        <span v-if="project.durationDays != null">{{ project.durationDays }}일</span>
      </p>
      <p v-if="project.phase === 'NEGOTIATION_CLOSED'">계약 확정 전에 협의가 종료됐어요.</p>
      <p v-else-if="project.nextAction">{{ project.nextAction.label }}</p>
      <p v-if="project.archived" class="muted">복구하면 내 프로젝트에서 다시 작업할 수 있어요.</p>
      <p v-else-if="project.phase === 'NEGOTIATING'" class="muted">초대나 지원 내역에서 계약 협의를 열 수 있어요.</p>
      <div class="project-actions">
        <RouterLink v-if="!project.archived && project.phase === 'NEGOTIATING'" :to="negotiationLink(project).to" class="text-link">
          {{ negotiationLink(project).text }}
        </RouterLink>
        <NegotiationClose v-if="!project.archived && project.phase === 'NEGOTIATING'"
          :workspace="project.workspaceId" :epoch="project.stateEpoch" :direct="project.entryRoute === 'DIRECT_INVITATION'"
          :disabled="busy" @closed="closed" />
        <RouterLink v-else-if="!project.archived && project.currentRevisionId" :to="'/change?workspace=' + project.workspaceId" class="text-link">계약·검수 확인</RouterLink>
        <button :disabled="busy" :aria-label="project.title + (project.archived ? ' 복구' : ' 보관')" @click="move(project)">
          {{ project.archived ? '복구' : '보관' }}
        </button>
      </div>
      <PublicFeedback v-if="project.counterpartId" :key="project.counterpartId" :member="project.counterpartId" label="상대방 프로필과 후기" />
      <FeedbackPanel v-if="project.phase === 'CLOSED_NORMAL' && !project.archived" :workspace="project.workspaceId" />
      <WorkspaceHistory :key="project.workspaceId + ':' + project.stateEpoch" :workspace="project.workspaceId" />
    </article>
  </div>
  <button v-if="cursor" :disabled="busy" @click="load(archived, true)">프로젝트 더 보기</button>
</template>

<style scoped>
.shortcuts, .contract-summary { display: flex; flex-wrap: wrap; gap: 8px 16px; }
.shortcuts { margin-bottom: 24px; }
.shortcuts a { color: #214fa8; font-weight: 600; text-decoration: underline; text-underline-offset: 4px; }
.project-filter label { display: flex; align-items: center; gap: 6px; font-size: .9rem; }
.project-filter select { width: auto; padding: 8px; border: 1px solid var(--border); border-radius: 8px; background: white; font: inherit; }
.project-filter, .project-actions { display: flex; align-items: center; flex-wrap: wrap; gap: 10px; }
.project-actions { justify-content: space-between; margin-top: 18px; }
.project-filter button[aria-pressed="true"] { background: #214fa8; color: white; border-color: #214fa8; }
</style>

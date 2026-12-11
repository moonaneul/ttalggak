<script setup lang="ts">
import { onMounted, ref } from 'vue'
import NegotiationClose from '../NegotiationClose.vue'
import { useAuthStore } from '../auth-store'
import { errorMessage, myProjects, phaseName, setProjectArchive, type DashboardProject, type NegotiationResult } from '../policy-api'

const auth = useAuthStore()
const rows = ref<DashboardProject[]>([])
const cursor = ref<string | null>(null)
const archived = ref(false)
const busy = ref(false)
const error = ref('')
const notice = ref('')

async function load(archive = archived.value, more = false) {
  if (busy.value) return
  busy.value = true
  error.value = notice.value = ''
  try {
    const page = await myProjects(archive, more ? cursor.value : null)
    archived.value = archive
    rows.value = more ? [...rows.value, ...page.items] : page.items
    cursor.value = page.nextCursor
  } catch (e) {
    error.value = errorMessage(e)
  } finally {
    busy.value = false
  }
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
      const page = await myProjects(archived.value, cursor.value)
      rows.value = page.items
      cursor.value = page.nextCursor
    }
  } catch (e) {
    error.value = errorMessage(e)
  } finally {
    busy.value = false
  }
}
function closed(result: NegotiationResult) {
  const project = rows.value.find(item => item.workspaceId === result.workspaceId)
  if (project) Object.assign(project, { phase: result.phase, stateEpoch: result.stateEpoch, nextAction: null })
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
  <div class="project-filter" role="group" aria-label="프로젝트 목록 선택">
    <button :aria-pressed="!archived" :disabled="busy" @click="load(false)">내 프로젝트</button>
    <button :aria-pressed="archived" :disabled="busy" @click="load(true)">보관함</button>
  </div>
  <p class="muted">보관해도 상대방의 목록과 두 사람의 할 일은 그대로 유지돼요.</p>
  <p v-if="error" role="alert" class="error">{{ error }}</p>
  <p role="status">{{ busy ? '내 작업을 확인하는 중…' : notice }}</p>
  <section v-if="!busy && !error && !rows.length" class="panel empty">
    <h2>{{ archived ? '보관한 프로젝트가 없어요' : '목록에 프로젝트가 없어요' }}</h2>
    <p class="muted">{{ archived ? '내 프로젝트에서 보관한 항목이 여기에 표시돼요.' : '보관함이나 등록한 공고를 확인해 보세요.' }}</p>
    <RouterLink v-if="!archived" to="/postings" class="text-link">내 공고 보기</RouterLink>
  </section>
  <div class="card-grid">
    <article v-for="project in rows" :key="project.workspaceId" class="panel">
      <span class="badge">{{ phaseName(project.phase) }}</span>
      <h2>{{ project.title }}</h2>
      <p class="muted">{{ project.mySide === 'CLIENT' ? '의뢰인으로 참여' : '개발자로 참여' }} · {{ project.counterpartNickname }}</p>
      <p v-if="project.nextAction">{{ project.nextAction.label }}</p>
      <p v-if="project.archived" class="muted">복구하면 내 프로젝트에서 다시 작업할 수 있어요.</p>
      <p v-else-if="project.phase === 'NEGOTIATING'" class="muted">계약 협의 중입니다. 확정 계약이 생기면 계약·검수를 확인할 수 있어요.</p>
      <div class="project-actions">
        <NegotiationClose v-if="!project.archived && project.phase === 'NEGOTIATING'"
          :workspace="project.workspaceId" :epoch="project.stateEpoch" :direct="project.entryRoute === 'DIRECT_INVITATION'"
          :disabled="busy" @closed="closed" />
        <RouterLink v-else-if="!project.archived && project.phase !== 'NEGOTIATION_CLOSED'" :to="'/change?workspace=' + project.workspaceId" class="text-link">계약·검수 확인</RouterLink>
        <button :disabled="busy" :aria-label="project.title + (project.archived ? ' 복구' : ' 보관')" @click="move(project)">
          {{ project.archived ? '복구' : '보관' }}
        </button>
      </div>
    </article>
  </div>
  <button v-if="cursor" :disabled="busy" @click="load(archived, true)">프로젝트 더 보기</button>
</template>

<style scoped>
.project-filter, .project-actions { display: flex; align-items: center; flex-wrap: wrap; gap: 10px; }
.project-actions { justify-content: space-between; margin-top: 18px; }
.project-filter button[aria-pressed="true"] { background: #214fa8; color: white; border-color: #214fa8; }
</style>

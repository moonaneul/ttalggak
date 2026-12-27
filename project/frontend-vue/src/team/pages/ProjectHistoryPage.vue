<script setup lang="ts">
import { displayText } from "../display-label"
import { onMounted, ref } from 'vue'
import WorkspaceHistory from '../WorkspaceHistory.vue'
import { errorMessage, myProject, phaseName, type DashboardProject } from '../policy-api'

const props = defineProps<{ workspaceId: string }>()
const project = ref<DashboardProject>()
const loading = ref(true)
const error = ref('')

async function load() {
  loading.value = true
  error.value = ''
  try {
    project.value = await myProject(props.workspaceId)
  } catch (cause) {
    error.value = errorMessage(cause)
  } finally {
    loading.value = false
  }
}

onMounted(load)
</script>

<template>
  <div class="page-head">
    <h1>프로젝트 진행 이력</h1>
    <RouterLink class="text-link" :to="{ name: 'my-projects' }">내 프로젝트</RouterLink>
  </div>
  <p v-if="loading" role="status">프로젝트를 불러오는 중…</p>
  <div v-else-if="error" class="panel">
    <p role="alert" class="error">{{ error }}</p>
    <button type="button" @click="load">다시 시도</button>
  </div>
  <section v-else-if="project" class="panel">
    <h2>{{ displayText(project.title) }}</h2>
    <span class="badge" :data-state="project.phase">{{ phaseName(project.phase) }}</span>
    <div v-if="project.phase === 'CLOSED_NORMAL'" class="actions">
      <RouterLink class="button-link" :to="{ name: 'projects', query: { workspace: project.workspaceId, section: 'completion' } }">
        프로젝트 완료 요약 보기
      </RouterLink>
    </div>
    <WorkspaceHistory :workspace="project.workspaceId" initially-expanded />
  </section>
  <p v-else class="panel" role="status">열 수 있는 프로젝트가 없어요.</p>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useAuthStore } from '../auth-store'
import { request } from '../session-api-client'
import { errorMessage, phaseName } from '../policy-api'
type Project = { workspaceId: string; title: string; mySide: string; phase: string; counterpartNickname: string; nextAction: { label: string; canAct: boolean } | null }
const auth = useAuthStore(), rows = ref<Project[]>([]), cursor = ref<string | null>(null), busy = ref(false), error = ref('')
async function load(more = false) { if (busy.value) return; busy.value = true; error.value = ''; try { const page = await request<{ items: Project[]; nextCursor: string | null }>('/members/me/workspaces?limit=20' + (more && cursor.value ? '&cursor=' + cursor.value : '')); rows.value = more ? [...rows.value, ...page.items] : page.items; cursor.value = page.nextCursor } catch (e) { error.value = errorMessage(e) } finally { busy.value = false } }
onMounted(() => load())
</script>
<template>
  <div class="page-head"><div><p class="eyebrow">오늘의 딸깍</p><h1>{{ auth.member?.nickname }}님의 작업</h1><p class="muted">함께하는 프로젝트와 다음 할 일을 확인하세요.</p></div><button :disabled="busy" @click="load()">새로고침</button></div>
  <p v-if="error" role="alert" class="error">{{ error }}</p><p v-if="busy" role="status">내 작업을 불러오는 중…</p>
  <section v-if="!busy && !rows.length" class="panel empty"><h2>진행 중인 프로젝트가 없어요</h2><p class="muted">등록한 공고와 받은 알림을 먼저 확인해 보세요.</p><RouterLink to="/postings" class="text-link">내 공고 보기</RouterLink></section>
  <div class="card-grid"><article v-for="project in rows" :key="project.workspaceId" class="panel"><span class="badge">{{ phaseName(project.phase) }}</span><h2>{{ project.title }}</h2><p class="muted">{{ project.mySide === 'CLIENT' ? '의뢰인으로 참여' : '개발자로 참여' }} · {{ project.counterpartNickname }}</p><p v-if="project.nextAction">{{ project.nextAction.label }}</p><p v-if="project.phase === 'NEGOTIATING'" class="muted">계약 협의 중입니다. 확정 계약이 생기면 계약·검수를 확인할 수 있어요.</p><RouterLink v-else :to="'/change?workspace=' + project.workspaceId" class="text-link">계약·검수 확인</RouterLink></article></div>
  <button v-if="cursor" :disabled="busy" @click="load(true)">프로젝트 더 보기</button>
</template>

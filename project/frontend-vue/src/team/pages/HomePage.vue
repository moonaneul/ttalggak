<script setup lang="ts">
import { onMounted, ref } from 'vue'
import type { RouteLocationRaw } from 'vue-router'
import { ArrowRight, ClipboardCheck, CodeXml, FilePlus2 } from 'lucide-vue-next'
import { useAuthStore } from '../auth-store'
import { canStartTrade } from '../access'
import { taskList, type DashboardAction } from '../change-api'
import { taskRoute } from '../dashboard-links'
import TaskDeadline from '../TaskDeadline.vue'

const auth = useAuthStore()
const pending = ref(true)
const error = ref(false)
const hasMore = ref(false)
const actions = ref<{ key: string; title: string; task: DashboardAction; to: RouteLocationRaw }[]>([])

async function loadActions() {
  pending.value = true
  error.value = false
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
    hasMore.value = Boolean(nextCursor)
  } catch {
    error.value = true
  } finally {
    pending.value = false
  }
}

onMounted(loadActions)
</script>

<template>
  <header class="page-head"><h1>홈</h1></header>
  <div class="home-workflows">
    <section class="panel home-workflow">
      <div class="home-icon"><FilePlus2 :size="23" aria-hidden="true" /></div>
      <div>
        <h2>개발 의뢰하기</h2>
        <p class="muted">필요한 작업을 정리하고 개발자를 모집할 수 있어요.</p>
      </div>
      <div class="home-actions">
        <RouterLink v-if="canStartTrade(auth.member)" :to="{ name: 'intake', query: { draft: 'new' } }" class="button-link primary">
          새 의뢰 작성 <ArrowRight :size="16" aria-hidden="true" />
        </RouterLink>
        <RouterLink :to="{ name: 'developer-directory' }" class="text-link">개발자 탐색</RouterLink>
      </div>
    </section>
    <section class="panel home-workflow">
      <div class="home-icon"><CodeXml :size="23" aria-hidden="true" /></div>
      <div>
        <h2>개발 프로젝트 찾기</h2>
        <p class="muted">모집 중인 프로젝트를 살펴보고 지원하세요.</p>
      </div>
      <div class="home-actions">
        <RouterLink :to="{ name: 'recruitment' }" class="button-link">
          공고 탐색 <ArrowRight :size="16" aria-hidden="true" />
        </RouterLink>
        <RouterLink :to="{ name: 'applications' }" class="text-link">내 지원</RouterLink>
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
      <button type="button" @click="loadActions">다시 불러오기</button>
    </div>
    <ul v-else-if="actions.length" class="home-task-list">
      <li v-for="action in actions" :key="action.key">
        <RouterLink :to="action.to">
          <span>
            <strong>{{ action.task.label }}</strong><small>{{ action.title }}</small>
            <TaskDeadline :task="action.task" review-only />
          </span>
          <ArrowRight :size="16" aria-hidden="true" />
        </RouterLink>
      </li>
    </ul>
    <p v-else class="muted">{{ hasMore ? '전체 할 일에서 다음 항목을 확인할 수 있어요.' : '지금 바로 처리할 일이 없어요.' }}</p>
  </section>
</template>

<style scoped>
.home-workflows { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 16px; margin-bottom: 22px; }
.home-workflow { display: grid; gap: 14px; align-content: start; min-width: 0; margin-bottom: 0; }
.home-icon { display: grid; place-items: center; width: 43px; height: 43px; border-radius: 10px; }
.home-icon { color: var(--primary); background: var(--soft); }
.home-workflow .muted { margin-top: 5px; }
.home-actions { display: flex; gap: 9px 16px; align-items: center; flex-wrap: wrap; }
.home-tasks { display: grid; gap: 12px; }
.home-tasks h2 { display: flex; gap: 8px; align-items: center; }
.home-task-list { list-style: none; padding: 0; margin: 0; }
.home-task-list a { display: flex; justify-content: space-between; align-items: center; gap: 12px; border-top: 1px solid var(--border); padding: 10px 3px; overflow-wrap: anywhere; }
.home-task-list a:hover { color: var(--blue-dark); }
.home-task-list small { display: block; }
@media (max-width: 620px) {
  .home-workflows { grid-template-columns: 1fr; gap: 10px; }
  .home-workflow { grid-template-columns: auto minmax(0, 1fr); column-gap: 12px; }
  .home-actions { grid-column: 2; }
}
</style>

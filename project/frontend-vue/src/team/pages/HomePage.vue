<script setup lang="ts">
import { onMounted, ref } from 'vue'
import type { RouteLocationRaw } from 'vue-router'
import { ArrowRight, ClipboardCheck, CodeXml, FilePlus2, FileCheck2, Handshake, PackageCheck } from 'lucide-vue-next'
import { useAuthStore } from '../auth-store'
import { canStartTrade } from '../access'
import { taskList, type DashboardAction } from '../change-api'
import { taskRoute } from '../dashboard-links'
import TaskDeadline from '../TaskDeadline.vue'
import GalleryCard from '../GalleryCard.vue'
import { publicGet } from '../session-api-client'
import type { Posting } from '../recruitment'
import { won } from '../contract-format'

const auth = useAuthStore()
const pending = ref(true)
const error = ref(false)
const hasMore = ref(false)
const recent = ref<Pick<Posting, 'postingId' | 'title' | 'budgetAmountWon' | 'recruitDeadline'>[]>([])
const recentError = ref(false)
const recentLoading = ref(false)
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

async function loadRecent() {
  recentLoading.value = true
  recentError.value = false
  try { recent.value = (await publicGet<{ items: typeof recent.value }>('/postings?status=OPEN&limit=3')).items }
  catch { recentError.value = true }
  finally { recentLoading.value = false }
}

const deadline = (value: string) => new Intl.DateTimeFormat('ko-KR', { month:'long', day:'numeric', timeZone:'Asia/Seoul' }).format(new Date(value))
onMounted(() => auth.member ? loadActions() : loadRecent())
</script>

<template>
  <div v-if="!auth.member" class="public-home">
    <section class="landing-hero">
      <div class="landing-copy">
        <h1>개발 외주,<br>처음부터 끝까지<br><em>명확하게.</em></h1>
        <p>원하는 기능을 정리하고 개발자를 찾아보세요. 계약부터 납품, 검수, 정산까지 한 곳에서 진행합니다.</p>
        <div class="landing-actions">
          <RouterLink :to="{ name: 'login', query: { next: '/intake?draft=new' } }" class="button-link primary">개발 의뢰하기 <ArrowRight :size="18" aria-hidden="true" /></RouterLink>
          <RouterLink :to="{ name: 'recruitment' }" class="button-link">프로젝트 찾아보기</RouterLink>
        </div>
      </div>
      <div class="landing-flow" aria-label="외주 진행 순서">
        <div class="flow-step"><div class="flow-icon"><FilePlus2 :size="24" aria-hidden="true" /></div><div><strong>의뢰 내용 정리</strong><p>필요한 기능과 작업 조건 작성</p></div></div>
        <div class="flow-step"><div class="flow-icon"><Handshake :size="24" aria-hidden="true" /></div><div><strong>개발자 선정 및 계약</strong><p>제안을 비교하고 양측 조건 확인</p></div></div>
        <div class="flow-step"><div class="flow-icon"><PackageCheck :size="24" aria-hidden="true" /></div><div><strong>납품과 검수</strong><p>합의한 기능과 결과물 확인</p></div></div>
        <div class="flow-step"><div class="flow-icon"><FileCheck2 :size="24" aria-hidden="true" /></div><div><strong>정산 및 완료</strong><p>수령 확인과 프로젝트 이력 보관</p></div></div>
      </div>
    </section>
    <section class="landing-projects" aria-labelledby="landing-projects-title">
      <header class="section-heading"><h2 id="landing-projects-title">지금 모집 중인 프로젝트</h2><RouterLink to="/recruitment" class="text-link">전체 공고 보기 <ArrowRight :size="15" aria-hidden="true" /></RouterLink></header>
      <p v-if="recentLoading" role="status" class="muted">공고를 불러오는 중…</p>
      <div v-else-if="recentError" class="panel fields"><p role="alert">공고를 불러오지 못했어요.</p><button type="button" @click="loadRecent">다시 불러오기</button></div>
      <p v-else-if="!recent.length" class="panel muted">현재 모집 중인 공고가 없어요.</p>
      <div v-else class="gallery-grid">
        <GalleryCard v-for="row in recent" :key="row.postingId" kind="posting" :title="row.title" badge="모집 중" badge-state="OPEN">
          <p class="landing-budget">{{ row.budgetAmountWon == null ? '예산 협의' : won(row.budgetAmountWon) }}</p>
          <p class="muted">{{ deadline(row.recruitDeadline) }} 모집 마감</p>
          <template #actions><RouterLink :to="{ name:'recruitment', query: { posting:row.postingId } }" class="button-link">공고 상세 <ArrowRight :size="15" aria-hidden="true" /></RouterLink></template>
        </GalleryCard>
      </div>
    </section>
    <section class="landing-reference panel"><div><h2>개발 외주 예산과 기간이 고민이라면?</h2><p class="muted">과거 개발 사업의 참고 사례를 확인해 보세요.</p></div><RouterLink to="/reference-projects" class="button-link">참고 사례 보기 <ArrowRight :size="16" aria-hidden="true" /></RouterLink></section>
  </div>
  <template v-else>
  <header class="page-head home-welcome"><div><h1>{{ auth.member.nickname }}님, 안녕하세요.</h1><p class="muted">새 프로젝트를 시작하거나 진행 중인 업무를 확인하세요.</p></div><RouterLink :to="{ name: 'my-projects' }" class="button-link">내 프로젝트 <ArrowRight :size="16" aria-hidden="true" /></RouterLink></header>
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
</template>

<style scoped>
.public-home { max-width: 1180px; margin: 0 auto; display: grid; gap: clamp(28px, 3.5vw, 44px); }
.landing-hero { display: grid; grid-template-columns: minmax(0, 1.15fr) minmax(0, .85fr); align-items: center; gap: clamp(18px, 5vw, 68px); padding: clamp(24px, 4vw, 48px); background: var(--paper); border: 1px solid var(--border); border-radius: 20px; }
.landing-copy h1 { font-size: clamp(36px, 4.7vw, 60px); font-weight: 830; letter-spacing: -.065em; line-height: 1.15; }
.landing-copy h1 em { font-style: normal; color: #b94a0f; }
.landing-copy p { max-width: 31rem; margin: 18px 0; font-size: clamp(15px, 1.6vw, 19px); line-height: 1.7; color: var(--muted); word-break: keep-all; }
.landing-actions { display: flex; flex-wrap: wrap; gap: 9px; }
.landing-actions .button-link { min-height: 48px; padding: 10px 16px; }
.landing-flow { border: 1px solid var(--border); background: var(--paper); padding: clamp(16px, 3vw, 28px); border-radius: 20px; }
.flow-step { display: flex; align-items: center; gap: 14px; padding: 16px 0; }
.flow-step + .flow-step { border-top: 1px solid var(--border); }
.flow-icon { display: grid; place-items: center; width: 46px; height: 46px; flex: none; border-radius: 12px; background: var(--soft); color: var(--primary); }
.flow-step strong { font-size: 16px; }
.flow-step p { margin-top: 4px; font-size: 14px; line-height: 1.5; color: var(--muted); word-break: keep-all; }
.landing-projects { display: grid; gap: 16px; }
.landing-projects h2, .landing-reference h2 { font-size: clamp(21px, 2.5vw, 27px); }
.landing-projects .text-link { display: inline-flex; align-items: center; gap: 5px; }
.landing-budget { font-size: 21px; font-weight: 800; letter-spacing: -.025em; }
.landing-reference { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 18px; }
.landing-reference p { margin-top: 7px; }
.home-welcome { padding-bottom: 10px; }
@media (max-width: 780px) { .landing-hero { grid-template-columns: 1fr; } .landing-flow { display: grid; grid-template-columns: repeat(2,minmax(0,1fr)); gap: 9px; } .flow-step { display: grid; gap: 8px; padding: 10px; } .flow-step + .flow-step { border-top: 0; } }
@media (max-width: 420px) { .landing-hero { padding: 22px; border-radius: 18px; } .landing-actions > a { width:100%; } .landing-flow { grid-template-columns: 1fr; } .flow-step { display:flex; padding: 8px 0; } .flow-step + .flow-step { border-top:1px solid var(--border); } }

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

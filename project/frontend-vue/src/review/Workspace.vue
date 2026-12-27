<script setup lang="ts">
import { ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { ArrowUpRight, PanelsTopLeft, ChevronRight } from 'lucide-vue-next'
import { inJourney, journey, resetJourney } from './journey'
import { canOpenProject, entryRedirect, hasInvitations, isPostingOwner } from './access'
import { resetConsultation } from './model'

const content = ref<HTMLElement | null>(null)
const router = useRouter()
watch(() => [journey.role, journey.account], () => {
  const target = entryRedirect(router.currentRoute.value.path)
  if (target) void router.replace(target)
})
function restart() {
  if (!confirm('이 탭의 시연 기록을 지우고 처음부터 시작할까요?')) return
  resetJourney()
  resetConsultation()
  router.push('/')
}
</script>

<template>
  <a class="skip" href="#content" @click.prevent="content?.focus()">본문으로 건너뛰기</a>
  <aside class="preview-label" aria-label="시연 모드">
    <span>시연용 화면 · 예시 데이터</span><a href="/team/#/">딸깍 서비스로 이동 →</a>
  </aside>
  <header class="global-header">
    <div class="wrap global-nav">
      <RouterLink class="wordmark" to="/" aria-label="딸깍 홈"><span class="brand-mark"><PanelsTopLeft :size="19" :stroke-width="2.3" /></span>딸깍</RouterLink>
      <nav class="main-links" aria-label="주요 메뉴">
        <RouterLink to="/" exact-active-class="active">홈</RouterLink>
        <RouterLink v-if="inJourney" to="/browse" exact-active-class="active">공고 찾기</RouterLink>
        <RouterLink v-if="isPostingOwner()" to="/posting" exact-active-class="active">내 공고</RouterLink>
        <RouterLink v-if="journey.role === 'developer' && hasInvitations()" to="/offer" exact-active-class="active">받은 지원 요청</RouterLink>
        <RouterLink v-if="canOpenProject()" to="/project" exact-active-class="active">프로젝트</RouterLink>
        <a href="/team/#/login">로그인</a>
        <a href="/team/#/">내 작업</a>
      </nav>
      <RouterLink v-if="journey.role === 'owner'" class="button primary nav-cta" :to="isPostingOwner() ? '/posting' : '/consult'">{{ isPostingOwner() ? '내 공고 관리' : '의뢰 시작' }} <ChevronRight :size="16" /></RouterLink>
    </div>
  </header>
  <main id="content" ref="content" tabindex="-1" :data-route="$route.path"><RouterView :key="$route.path" /></main>
  <footer class="review-footer">
    <div class="wrap footer-row">
      <div><strong>딸깍</strong><p>소상공인을 위한 웹사이트 외주 · SSAFY</p></div>
      <div class="footer-links" v-if="inJourney">
        <RouterLink to="/guide">이용 방법</RouterLink>
        <button v-if="journey.posting" class="button text demo-only" type="button" @click="restart">시연 다시 시작</button>
      </div>
      <a v-else href="/demo/">전체 시연 <ArrowUpRight :size="15" /></a>
    </div>
  </footer>
</template>

<style scoped>
.preview-label { display:flex; justify-content:center; align-items:center; gap:6px 18px; flex-wrap:wrap; padding:7px 12px; color:#464d58; background:#f4f5f7; font-size:13px; }
.preview-label a { color:#252830; font-weight:700; text-decoration:underline; text-underline-offset:3px; }
</style>

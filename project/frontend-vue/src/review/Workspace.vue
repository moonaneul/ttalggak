<script setup lang="ts">
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { ArrowUpRight, PanelsTopLeft, ChevronRight } from 'lucide-vue-next'
import { inJourney, journey, resetJourney } from './journey'
import { resetConsultation } from './model'

const content = ref<HTMLElement | null>(null)
const router = useRouter()
function restart() {
  if (!confirm('이 탭의 시연 기록을 지우고 처음부터 시작할까요?')) return
  resetJourney()
  resetConsultation()
  router.push('/')
}
</script>

<template>
  <a class="skip" href="#content" @click.prevent="content?.focus()">본문으로 건너뛰기</a>
  <header class="global-header">
    <div class="wrap global-nav">
      <RouterLink class="wordmark" to="/" aria-label="딸깍 홈"><span class="brand-mark"><PanelsTopLeft :size="19" :stroke-width="2.3" /></span>딸깍</RouterLink>
      <nav class="main-links" aria-label="주요 메뉴">
        <RouterLink to="/" exact-active-class="active">홈</RouterLink>
        <RouterLink v-if="inJourney" to="/browse" exact-active-class="active">공고 찾기</RouterLink>
        <RouterLink to="/developers" exact-active-class="active">개발자 찾기</RouterLink>
        <RouterLink :to="inJourney ? '/project' : '/analysis'" exact-active-class="active">프로젝트</RouterLink>
        <a href="/team/#/login">로그인</a>
        <a href="/team/#/mypage">마이페이지</a>
      </nav>
      <RouterLink class="button primary nav-cta" :to="inJourney && journey.posting ? journey.current : '/consult'">{{ inJourney && journey.posting ? '진행 화면' : '의뢰 시작' }} <ChevronRight :size="16" /></RouterLink>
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

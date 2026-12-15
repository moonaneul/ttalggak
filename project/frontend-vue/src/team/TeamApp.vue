<script setup lang="ts">
import { nextTick, onMounted, provide, ref, watch } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { PanelsTopLeft, ChevronRight, Bell, LogOut, Menu, X } from 'lucide-vue-next'
import { useAuthStore } from './auth-store'
import { publicGet, type LogoutScope } from './session-api-client'
import { errorMessage } from './policy-api'
const auth = useAuthStore(), router = useRouter(), route = useRoute(), logoutDialog = ref<HTMLDialogElement>(), scope = ref<LogoutScope | ''>(''), busy = ref(false), testEnvironment = ref(false)
provide('testEnvironment', testEnvironment)
const content = ref<HTMLElement>()
const navOpen = ref(false)
const destinations = ref<HTMLElement>()
async function revealSection() {
  await nextTick()
  const nav = destinations.value
  if (!nav) return
  const active = nav.querySelector<HTMLElement>('a.active')
  if (!active || active.offsetLeft < nav.clientWidth) nav.scrollLeft = 0
  else nav.scrollLeft = nav.scrollWidth - nav.clientWidth
}
const sections = [
  ['/', '내 작업'], ['/intake', '의뢰와 초대'], ['/postings', '내 공고'],
  ['/recruitment', '공고 탐색'], ['/applications', '내 지원'], ['/requests', '받은 지원 요청'], ['/profile', '개발자 프로필'],
] as const
const isCurrent = (path: string) => route.path === path
  || (path === '/postings' && route.path.startsWith('/postings/'))
  || (path === '/' && route.path === '/home')
watch(() => route.fullPath, () => { navOpen.value = false })
watch([() => route.fullPath, navOpen, destinations], revealSection)
function openLogout() { scope.value = ''; logoutDialog.value?.showModal() }
async function logout() { if (!scope.value || busy.value) return; busy.value = true; try { await auth.logout(scope.value); logoutDialog.value?.close() } catch (e) { auth.notice = '서버의 로그아웃을 확인하지 못했습니다. ' + errorMessage(e) } finally { busy.value = false; await router.replace('/login') } }
watch(() => auth.member, member => { if (!member && !route.meta.public) void router.replace('/login') })
onMounted(async () => { try { testEnvironment.value = (await publicGet<{ status: string }>('/registration-policy')).status === 'DRAFT' } catch { /* login view handles network errors */ } })
</script>
<template>
  <div class="team-app" :data-view="route.name">
    <a class="skip" href="#team-content" @click.prevent="content?.focus()">본문으로 건너뛰기</a>
    <header class="service-header">
      <nav class="service-nav" aria-label="주요 메뉴" :class="{ expanded: navOpen }">
        <div v-if="auth.member || testEnvironment" class="utility-bar">
          <div class="nav-width utility-links">
            <span v-if="testEnvironment" class="test-note">통합 검증 환경입니다. 합성 계정과 테스트 자료로 이용해 주세요.</span>
            <template v-if="auth.member">
              <span class="who">{{ auth.member.nickname }}님</span>
              <RouterLink to="/notifications"><Bell :size="14" aria-hidden="true" />알림</RouterLink>
              <RouterLink to="/mypage">마이페이지</RouterLink>
              <RouterLink to="/account">회원정보</RouterLink>
              <button class="signout" type="button" @click="openLogout"><LogOut :size="14" aria-hidden="true"/>로그아웃</button>
            </template>
          </div>
        </div>
        <div class="nav-width service-row">
          <RouterLink to="/" class="wordmark" aria-label="딸깍 홈"><span class="brand-mark"><PanelsTopLeft :size="19" :stroke-width="2.3" aria-hidden="true" /></span>딸깍</RouterLink>
          <template v-if="auth.member">
            <div ref="destinations" id="service-destinations" class="destinations" @click="navOpen = false">
              <RouterLink v-for="[path, label] in sections" :key="path" :to="path" :class="{ active: isCurrent(path) }">{{ label }}</RouterLink>
            </div>
            <RouterLink to="/change" class="button primary work-link">계약·검수 <ChevronRight :size="16" aria-hidden="true" /></RouterLink>
            <button class="nav-toggle" type="button" aria-controls="service-destinations" :aria-expanded="navOpen" :aria-label="navOpen ? '메뉴 한 줄로 보기' : '전체 메뉴 보기'" @click="navOpen = !navOpen">
              <component :is="navOpen ? X : Menu" :size="20" aria-hidden="true" />
            </button>
          </template>
          <RouterLink v-else-if="route.path === '/login'" to="/register" class="button outline">새 계정 만들기</RouterLink>
          <RouterLink v-else to="/login" class="button outline">로그인</RouterLink>
        </div>
      </nav>
    </header>
    <div class="app-layout" :class="{ anonymous: !auth.member }">
      <main ref="content" id="team-content" class="app-content" tabindex="-1"><RouterView :key="route.fullPath" /></main>
    </div>
    <dialog ref="logoutDialog" class="modal" aria-labelledby="logout-title" @cancel="busy && $event.preventDefault()"><div class="page-head"><h2 id="logout-title">로그아웃 범위 선택</h2><button :disabled="busy" @click="logoutDialog?.close()" aria-label="닫기">닫기</button></div><form class="fields" @submit.prevent="logout"><p>어디에서 로그아웃할지 선택해 주세요.</p><label class="radio-option"><input v-model="scope" type="radio" value="CURRENT" name="logout-scope" required><span><strong>이 로그인에서만</strong><small>다른 기기의 로그인은 유지합니다.</small></span></label><label class="radio-option"><input v-model="scope" type="radio" value="ALL" name="logout-scope" required><span><strong>모든 로그인에서</strong><small>다른 기기에서도 다시 로그인해야 합니다.</small></span></label><button class="primary" :disabled="busy || !scope">{{ busy ? '로그아웃 중…' : '선택한 범위에서 로그아웃' }}</button></form></dialog>
  </div>
</template>

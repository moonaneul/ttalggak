<script setup lang="ts">
import { computed, onMounted, provide, ref, watch } from 'vue'
import { useRouter, useRoute, type RouteLocationRaw } from 'vue-router'
import { Bell, BookOpen, ChevronDown, ClipboardList, FileText, Flag, FolderOpen, House, LogOut, MousePointer2, Search, Send, Shield, UserRound, UsersRound } from 'lucide-vue-next'
import { useAuthStore } from './auth-store'
import { publicGet } from './session-api-client'

const auth = useAuthStore()
const router = useRouter()
const route = useRoute()
const testEnvironment = ref(false)
const content = ref<HTMLElement>()
const accountMenu = ref<HTMLDetailsElement>()
const admin = computed(() => auth.member?.accountType === 'ADMIN' && auth.member.status === 'ACTIVE')
provide('testEnvironment', testEnvironment)

type Link = { to: RouteLocationRaw; text: string; icon: typeof UserRound; keys: string[] }
const navigation: { label: string; links: Link[] }[] = [
  { label: '내 공간', links: [
    { to: '/', text: '홈', icon: House, keys: ['home'] },
    { to: '/mypage', text: '내 할 일', icon: ClipboardList, keys: ['mypage'] },
    { to: '/my-projects', text: '내 프로젝트', icon: FolderOpen, keys: ['my-projects', 'projects', 'project-history', 'contract-copy', 'initial-contract', 'selected-contract'] },
  ] },
  { label: '찾아보기', links: [
    { to: '/recruitment', text: '공고 탐색', icon: Search, keys: ['recruitment'] },
    { to: '/developers', text: '개발자 탐색', icon: UsersRound, keys: ['developers'] },
    { to: '/reference-projects', text: '과거 사업 참고 사례', icon: BookOpen, keys: ['reference-projects', 'reference-project'] },
  ] },
  { label: '모집과 지원', links: [
    { to: '/postings', text: '내 공고', icon: FileText, keys: ['postings', 'drafts', 'sent-invitations', 'sent-requests'] },
    { to: '/applications', text: '내 지원', icon: Send, keys: ['applications', 'received-invitations', 'received-requests'] },
  ] },
]
const adminNavigation = [{ label: '운영', links: [
  { to: '/admin/reports', text: '신고 관리', icon: Flag, keys: ['admin-reports'] },
  { to: '/admin/restrictions', text: '계정·공고 제한 관리', icon: Shield, keys: ['admin-restrictions'] },
] }]

const activeLink = computed(() => {
  const name = String(route.name)
  if (name === 'intake') {
    if (route.query.box === 'sent') return 'sent-invitations'
    if (route.query.box === 'received' || route.query.invitation || route.query.section === 'invitations') return 'received-invitations'
    return 'drafts'
  }
  if (name === 'support-requests') return route.query.box === 'sent' ? 'sent-requests' : 'received-requests'
  if (['postings', 'posting-applicants', 'posting-recommendations'].includes(name)
      || (name === 'posting-detail' && route.query.from === 'postings')) return 'postings'
  if (name === 'developer-portfolio') {
    if (route.query.application && route.params.memberId === auth.member?.memberId) return 'applications'
    if (!route.query.from && !route.query.application && !route.query.posting && route.params.memberId === auth.member?.memberId) return 'profile'
    return route.query.posting || route.query.application ? 'postings' : 'developers'
  }
  if (name === 'developer-directory') return 'developers'
  if (name === 'application-history') return 'applications'
  return name
})

watch(() => auth.member, member => {
  if (!member && route.meta.access !== 'guest' && route.meta.access !== 'public') void router.replace('/login')
})
watch(() => route.fullPath, () => { if (accountMenu.value) accountMenu.value.open = false })
onMounted(async () => {
  try { testEnvironment.value = (await publicGet<{ status: string }>('/registration-policy')).status === 'DRAFT' }
  catch { /* 로그인 화면에서 연결 오류를 안내합니다. */ }
})
</script>

<template>
  <div class="team-app">
    <a class="skip" href="#team-content" @click.prevent="content?.focus()">본문으로 건너뛰기</a>
    <div v-if="testEnvironment" class="environment-note">테스트 환경</div>
    <header class="app-header">
      <RouterLink to="/" class="brand" aria-label="딸깍 홈">
        <span class="brand-symbol"><MousePointer2 :size="19" aria-hidden="true" /></span>딸깍
      </RouterLink>
      <div v-if="auth.member" class="header-actions">
        <RouterLink v-if="!admin" to="/notifications" class="header-link">
          <Bell :size="18" aria-hidden="true" /> 알림
        </RouterLink>
        <details ref="accountMenu" class="account-menu" @keydown.esc="accountMenu?.removeAttribute('open')">
          <summary class="header-link"><UserRound :size="18" aria-hidden="true" />
            <span class="member-name">{{ auth.member.nickname }}</span><ChevronDown :size="14" aria-hidden="true" />
          </summary>
          <div class="account-menu-links">
            <RouterLink v-if="!admin" to="/profile">개발자 프로필</RouterLink>
            <RouterLink to="/account">회원정보</RouterLink>
            <button type="button" :disabled="auth.logoutPending" @click="auth.logout('CURRENT')">
              <LogOut :size="16" aria-hidden="true" /> 로그아웃
            </button>
          </div>
        </details>
      </div>
      <nav v-else class="header-actions" aria-label="비회원 메뉴">
        <RouterLink :to="{ name: 'recruitment' }" class="header-link">공고 탐색</RouterLink>
        <RouterLink :to="{ name: 'reference-projects' }" class="header-link guest-reference">참고 사례</RouterLink>
        <RouterLink v-if="route.name !== 'login'" to="/login" class="header-link">로그인</RouterLink>
        <RouterLink v-if="route.name !== 'local-signup'" to="/register" class="button-link primary guest-signup">회원가입</RouterLink>
      </nav>
    </header>
    <div class="app-layout" :class="{ anonymous: !auth.member }">
      <nav v-if="auth.member" class="app-nav" aria-label="주요 메뉴">
        <div v-for="group in admin ? adminNavigation : navigation" :key="group.label" class="nav-group">
          <p class="nav-label">{{ group.label }}</p>
          <RouterLink v-for="link in group.links" :key="link.text" :to="link.to" custom v-slot="{ href, navigate }">
            <a :href="href" :class="{ current: link.keys.includes(activeLink) }"
              :aria-current="link.keys.includes(activeLink) ? 'location' : undefined" @click="navigate">
              <component :is="link.icon" :size="17" aria-hidden="true" /> {{ link.text }}
            </a>
          </RouterLink>
        </div>
      </nav>
      <main id="team-content" ref="content" class="app-content" tabindex="-1">
        <RouterView :key="route.fullPath + ':' + (auth.member?.memberId ?? 'guest')" />
      </main>
    </div>
  </div>
</template>

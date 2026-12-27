<script setup lang="ts">
import { displayName } from "./display-label"
import { computed, onMounted, provide, ref, watch } from 'vue'
import { useRouter, useRoute, type RouteLocationRaw } from 'vue-router'
import { Bell, ChevronDown, ClipboardList, FileText, Flag, FolderOpen, House, LayoutDashboard, LogOut, MousePointer2, Search, Send, Shield, UserRound, UsersRound } from 'lucide-vue-next'
import TeamNavigation from './TeamNavigation.vue'
import { useAuthStore } from './auth-store'
import { useNotificationBadge } from './notification-badge'
import { publicGet } from './session-api-client'

const auth = useAuthStore()
const router = useRouter()
const route = useRoute()
const testEnvironment = ref(false)
const explainBrand = ref(false)
// Keep the editor mounted when a new draft gets its permanent server ID.
const viewRevision = ref(0)
let savedDraftPath = ''
watch(() => route.fullPath, path => {
  explainBrand.value = false
  if (path !== savedDraftPath) viewRevision.value++
}, { flush: 'sync' })
provide('pinSavedDraft', async (id: string) => {
  if (route.name !== 'intake' || route.query.draft !== 'new' || !/^[1-9]\d*$/.test(id)) return
  const target = { name: 'intake', query: { ...route.query, draft: id }, hash: route.hash }
  savedDraftPath = router.resolve(target).fullPath
  try { await router.replace(target) } finally { savedDraftPath = '' }
})
const content = ref<HTMLElement>()
const accountMenu = ref<HTMLDetailsElement>()
const admin = computed(() => auth.member?.accountType === 'ADMIN' && auth.member.status === 'ACTIVE')
const unread = useNotificationBadge(() => admin.value ? undefined : auth.member?.memberId)
provide('testEnvironment', testEnvironment)

type Link = { to: RouteLocationRaw; text: string; icon: typeof UserRound; keys: string[] }
const guestBrowse = computed(() => !auth.member && route.name === 'recruitment')
const guestNavigation = [{ label: '둘러보기', links: [
  { to: '/', text: '홈', icon: House, keys: ['home'] },
  { to: '/recruitment', text: '공고 탐색', icon: Search, keys: ['recruitment'] },
] }]
const adminNavigation = [{ label: '운영', links: [
  { to: '/admin', text: '관리자 홈', icon: House, keys: ['admin'] },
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
    <header class="app-header">
      <RouterLink to="/" class="brand" aria-label="딸깍 홈" aria-describedby="brand-purpose"
        @mouseenter="explainBrand = true" @mouseleave="explainBrand = false"
        @focus="explainBrand = true" @blur="explainBrand = false" @keydown.esc="explainBrand = false" @click="explainBrand = false">
        <span class="brand-symbol"><MousePointer2 :size="19" aria-hidden="true" /></span>
        <svg class="brand-word" viewBox="0 0 64 32" fill="none" stroke="currentColor" stroke-width="3.8" aria-hidden="true">
          <path d="M10 4H3v8h7M20 4h-7v8h7M24 1v14m0-7h6M4 18h20v5.5H6V29h20"/>
          <path d="M33 4h8v11M43.5 4h8v11M56 1v16m0-8h6M35 20h21v11"/>
        </svg>
        <span v-show="explainBrand" id="brand-purpose" role="tooltip">개발자 찾기부터 계약, 검수, 정산까지 한곳에서 관리하세요.</span>
      </RouterLink>
      <div v-if="auth.member" class="header-actions">
        <RouterLink v-if="!admin" to="/notifications" class="header-link notification-link"
          :aria-label="unread ? '알림, 안 읽음 ' + (unread > 99 ? '100건 이상' : unread + '건') : '알림'">
          <span class="bell-icon">
            <Bell :size="20" aria-hidden="true" />
            <span v-if="unread" class="bell-count" aria-hidden="true">{{ unread > 99 ? '99+' : unread }}</span>
          </span>
          <span class="bell-label">알림</span>
        </RouterLink>
        <details ref="accountMenu" class="account-menu" @keydown.esc="accountMenu?.removeAttribute('open')">
          <summary class="header-link"><UserRound :size="18" aria-hidden="true" />
            <span class="member-name">{{ displayName(auth.member.nickname) }}</span><ChevronDown :size="14" aria-hidden="true" />
          </summary>
          <div class="account-menu-links">
            <RouterLink v-if="!admin" to="/profile">개발자 프로필</RouterLink>
            <RouterLink to="/account">{{ admin ? '관리자 보안 설정' : '회원정보' }}</RouterLink>
            <button type="button" :disabled="auth.logoutPending" @click="auth.logout('CURRENT')">
              <LogOut :size="16" aria-hidden="true" /> 로그아웃
            </button>
          </div>
        </details>
      </div>
      <nav v-else class="header-actions" aria-label="비회원 메뉴">
        <RouterLink :to="{ name: 'recruitment' }" class="header-link">공고 탐색</RouterLink>
        <RouterLink v-if="route.name !== 'login'" to="/login" class="header-link">로그인</RouterLink>
        <RouterLink v-if="route.name !== 'local-signup'" to="/register" class="button-link primary guest-signup">회원가입</RouterLink>
      </nav>
    </header>
    <div class="app-layout" :class="{ anonymous: !auth.member && !guestBrowse }">
      <TeamNavigation v-if="auth.member && !admin" />
      <nav v-if="admin || guestBrowse" class="app-nav" aria-label="주요 메뉴">
        <div v-for="group in guestBrowse ? guestNavigation : adminNavigation" :key="group.label" class="nav-group">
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
        <RouterView :key="viewRevision + ':' + (auth.member?.memberId ?? 'guest')" />
      </main>
    </div>
  </div>
</template>

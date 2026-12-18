<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, provide, ref, watch } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { PanelsTopLeft, ChevronRight, ChevronLeft, Bell, LogOut, Menu, X, Settings, CircleUserRound, FlaskConical } from 'lucide-vue-next'
import PersonMark from './PersonMark.vue'
import { useAuthStore } from './auth-store'
import { publicGet, type LogoutScope } from './session-api-client'
import { errorMessage } from './policy-api'
import { nextQuery } from './navigation'
const auth = useAuthStore(), router = useRouter(), route = useRoute(), logoutDialog = ref<HTMLDialogElement>(), scope = ref<LogoutScope | ''>(''), busy = ref(false), testEnvironment = ref(false)
const admin = computed(() => auth.member?.accountType === 'ADMIN' && auth.member.status === 'ACTIVE')
const memberNavigation = computed(() => auth.member?.accountType === 'USER')
const continuation = computed(() => nextQuery(router, route.meta.guestOnly ? route.query.next :
  route.name === 'recruitment' || route.name === 'posting-detail' ? route.fullPath : undefined))
provide('testEnvironment', testEnvironment)
const content = ref<HTMLElement>()
const navOpen = ref(false)
const destinations = ref<HTMLElement>()
const toggler = ref<HTMLButtonElement>()
const canBack = ref(false), canNext = ref(false)
let observer: ResizeObserver | undefined
function edges() {
  const n = destinations.value
  canBack.value = !!n && n.scrollLeft > 2
  canNext.value = !!n && n.scrollLeft + n.clientWidth < n.scrollWidth - 2
}
function shift(dir: number) {
  const n = destinations.value
  if (!n) return
  n.scrollBy({ left: dir * n.clientWidth })
  edges()
}
function reveal(link?: HTMLElement | null) {
  const n = destinations.value
  if (!n || navOpen.value) return
  const el = link ?? n.querySelector<HTMLElement>('a.active')
  if (el) {
    const { left, right } = el.getBoundingClientRect(), box = n.getBoundingClientRect()
    if (right > box.right + 0.5) n.scrollLeft += right - box.right + 8
    if (left < box.left - 0.5) n.scrollLeft -= box.left - left + 8
  } else n.scrollLeft = 0
  edges()
}
function closeMenu() {
  if (navOpen.value) { navOpen.value = false; toggler.value?.focus() }
}
function checkMenuAfterTab() {
  if (!navOpen.value) return
  // Wait for native Tab navigation. Collapsing on blur can move a pointer target before its click.
  requestAnimationFrame(() => {
    const next = document.activeElement
    if (next !== toggler.value && !destinations.value?.contains(next)) navOpen.value = false
  })
}
function resizeNav() {
  if (window.innerWidth > 1020) navOpen.value = false
  reveal()
}
// Mobile keyboards can shrink only the visual viewport. Never move focus,
// reset the draft or scroll an unrelated page after the user navigates.
let viewportFrame = 0
function fitFocusedField() {
  const field = document.activeElement
  if (!(field instanceof HTMLTextAreaElement || field instanceof HTMLInputElement || field instanceof HTMLSelectElement)
      || !field.closest('.team-app') || field.matches('input[type=checkbox],input[type=radio],input[type=hidden]')) return
  cancelAnimationFrame(viewportFrame)
  viewportFrame = requestAnimationFrame(() => {
    const view = window.visualViewport
    if (field !== document.activeElement || !field.isConnected || (view && view.scale > 1.05)) return
    const top = (view?.offsetTop ?? 0) + 12
    const bottom = (view?.offsetTop ?? 0) + (view?.height ?? window.innerHeight) - 12
    const bounds = field.getBoundingClientRect()
    if (bounds.height > bottom - top || (bounds.top >= top && bounds.bottom <= bottom)) return
    field.scrollIntoView({ block: 'nearest', inline: 'nearest', behavior: 'instant' })
    const next = field.getBoundingClientRect()
    const delta = next.top < top ? next.top - top : Math.max(0, next.bottom - bottom)
    if (delta && !field.closest('dialog')) window.scrollBy({ top: delta, behavior: 'instant' })
  })
}
onMounted(() => {
  window.addEventListener('resize', resizeNav)
  window.addEventListener('resize', fitFocusedField)
  window.visualViewport?.addEventListener('resize', fitFocusedField)
})
onBeforeUnmount(() => {
  observer?.disconnect()
  cancelAnimationFrame(viewportFrame)
  window.removeEventListener('resize', resizeNav)
  window.removeEventListener('resize', fitFocusedField)
  window.visualViewport?.removeEventListener('resize', fitFocusedField)
})
const sections = [
  ['/home', '내 작업'], ['/intake', '의뢰와 초대'], ['/postings', '내 공고'],
  ['/recruitment', '공고 탐색'], ['/applications', '내 지원'], ['/requests', '받은 지원 요청'], ['/profile', '개발자 프로필'],
] as const
function currentSection() {
  const path = route.path
  if (['home', 'my-projects', 'developer-directory', 'reference-projects', 'reference-project'].includes(String(route.name))) return '/home'
  if (route.name === 'application-history') return '/applications'
  if (route.name === 'project-history' || route.name === 'contract-copy') return '/change'
  if (route.name === 'support-requests' && route.query.box === 'sent') return '/postings'
  if (['projects', 'selected-contract', 'initial-contract'].includes(String(route.name))) return '/change'
  if (route.name === 'developer-portfolio') {
    if (route.query.application && route.params.memberId === auth.member?.memberId) return '/applications'
    if (route.query.posting || route.query.application) return '/postings'
    return route.params.memberId === auth.member?.memberId ? '/profile' : '/home'
  }
  if (route.name === 'posting-detail' && route.query.from !== 'postings') {
    if (route.query.from === 'applications') return '/applications'
    if (route.query.from === 'requests') return '/requests'
    return route.query.from === 'notifications' ? '/notifications' : '/recruitment'
  }
  if (path.startsWith('/postings/')) return '/postings'
  return path
}
const isCurrent = (path: string) => currentSection() === path
watch(() => route.fullPath, () => { navOpen.value = false })
watch(destinations, nav => {
  observer?.disconnect()
  if (nav) {
    observer = new ResizeObserver(() => reveal())
    observer.observe(nav.parentElement ?? nav)
    document.fonts.ready.then(() => reveal())
  }
})
watch([() => route.fullPath, navOpen, destinations], async () => { await nextTick(); reveal() })
function cycleDialog(event: KeyboardEvent) {
  const dialog = logoutDialog.value
  if (!dialog) return
  const close = dialog.querySelector<HTMLButtonElement>('button[aria-label="닫기"]:enabled')
  const choice = dialog.querySelector<HTMLInputElement>('input:checked') ?? dialog.querySelector<HTMLInputElement>('input[type=radio]')
  const submit = dialog.querySelector<HTMLButtonElement>('button[type=submit]:enabled')
  if (event.shiftKey && document.activeElement === close) {
    event.preventDefault()
    const last = submit ?? choice
    last?.focus()
  } else if (!event.shiftKey && (document.activeElement === submit ||
      (!submit && document.activeElement instanceof HTMLInputElement))) {
    event.preventDefault()
    close?.focus()
  }
}
function openLogout() { scope.value = ''; logoutDialog.value?.showModal() }
async function logout() {
  if (!scope.value || busy.value) return
  busy.value = true
  try { await auth.logout(scope.value) }
  catch (e) { auth.notice = '서버의 로그아웃을 확인하지 못했습니다. ' + errorMessage(e) }
  finally {
    logoutDialog.value?.close()
    await router.replace('/')
    busy.value = false
  }
}
watch(() => auth.member, member => {
  if (member) return
  logoutDialog.value?.close()
  navOpen.value = false
  if (busy.value || auth.logoutPending || route.meta.public) return
  const query = auth.sessionExpired ? nextQuery(router, route.fullPath) : {}
  void router.replace({ name: 'login', query })
})
onMounted(async () => { try { testEnvironment.value = (await publicGet<{ status: string }>('/registration-policy')).status === 'DRAFT' } catch { /* login view handles network errors */ } })
</script>
<template>
  <div class="team-app" :data-view="route.name">
    <a class="skip" href="#team-content" @click.prevent="content?.focus()">본문으로 건너뛰기</a>
    <header class="service-header">
      <nav class="service-nav" aria-label="주요 메뉴" @keydown.esc="closeMenu" :class="{ expanded: navOpen }">
        <div v-if="auth.member || testEnvironment" class="utility-bar">
          <div class="nav-width utility-links">
            <span v-if="testEnvironment" class="test-note" title="합성 계정과 테스트 자료로 이용해 주세요.">
              <FlaskConical :size="16" aria-hidden="true" /><b>통합 검증<span> 환경</span></b><span class="note-detail">합성 계정과 테스트 자료로 이용해 주세요.</span>
            </span>
            <template v-if="auth.member">
              <span class="who" :title="auth.member.nickname"><PersonMark :name="auth.member.nickname" :size="24"/><span>{{ auth.member.nickname }}님</span></span>
              <template v-if="memberNavigation">
                <RouterLink to="/notifications" aria-label="알림" title="알림"><Bell :size="16" aria-hidden="true"/><span>알림</span></RouterLink>
                <RouterLink to="/mypage" aria-label="마이페이지" title="마이페이지 · 할 일과 상대방 응답"><CircleUserRound :size="16" aria-hidden="true"/><span>마이페이지</span></RouterLink>
                <RouterLink to="/account" aria-label="회원정보" title="회원정보 · 계정 설정"><Settings :size="16" aria-hidden="true"/><span>회원정보</span></RouterLink>
              </template>
              <button :disabled="auth.logoutPending" class="signout" type="button" aria-label="로그아웃" title="로그아웃" @click="openLogout"><LogOut :size="16" aria-hidden="true"/><span>로그아웃</span></button>
            </template>
          </div>
        </div>
        <div class="nav-width service-row">
          <RouterLink to="/" class="wordmark" aria-label="딸깍 홈" aria-current-value="false"><span class="brand-mark"><PanelsTopLeft :size="20" :stroke-width="2.3" aria-hidden="true" /></span>딸깍</RouterLink>
          <template v-if="auth.member && memberNavigation">
            <button ref="toggler" class="nav-toggle" type="button" aria-controls="service-destinations" :aria-expanded="navOpen" :aria-label="navOpen ? '메뉴 한 줄로 보기' : '전체 메뉴 보기'" @click="navOpen = !navOpen" @keydown.tab="checkMenuAfterTab">
              <component :is="navOpen ? X : Menu" :size="20" aria-hidden="true" /><span>{{ navOpen ? '접기' : '전체' }}</span>
            </button>
            <div class="nav-track" @keydown.tab="checkMenuAfterTab">
              <div v-if="navOpen" class="menu-identity">
                <PersonMark :name="auth.member.nickname" :size="28"/><strong>{{ auth.member.nickname }}님</strong>
              </div>
              <button v-show="!navOpen" :disabled="!canBack" class="nav-edge back" aria-label="앞 메뉴 보기" type="button" @click="shift(-1)"><ChevronLeft :size="18" aria-hidden="true"/></button>
              <div ref="destinations" id="service-destinations" class="destinations" @scroll.passive="edges" @focusin="reveal($event.target as HTMLElement)" @click="navOpen = false">
                <RouterLink v-for="[path, label] in sections" :key="path" :to="path" :class="{ active: isCurrent(path) }" :aria-current="isCurrent(path) ? 'page' : undefined">{{ label }}</RouterLink>
              </div>
              <button v-show="!navOpen" :disabled="!canNext" class="nav-edge next" aria-label="뒤 메뉴 보기" type="button" @click="shift(1)"><ChevronRight :size="18" aria-hidden="true"/></button>
            </div>
            <RouterLink to="/change" class="button primary work-link" :aria-current="isCurrent('/change') ? 'page' : undefined">계약·검수 <ChevronRight :size="16" aria-hidden="true" /></RouterLink>
          </template>
          <div v-else class="public-links">
            <RouterLink class="guide-link" to="/#guide" :aria-current-value="route.hash === '#guide' ? 'location' : 'false'">이용 안내</RouterLink>
            <RouterLink to="/recruitment" :aria-current="isCurrent('/recruitment') ? 'page' : undefined">공고 탐색</RouterLink>
            <RouterLink to="/reference-projects" aria-label="과거 사업 참고 사례" :aria-current="route.name === 'reference-project' ? 'page' : undefined">참고 사례</RouterLink>
            <RouterLink v-if="admin" to="/admin" class="button primary">관리자</RouterLink>
            <RouterLink v-else-if="auth.member" to="/" class="button primary">홈</RouterLink>
            <RouterLink v-else-if="route.name === 'login'" :to="{ name: 'local-signup', query: continuation }" class="button outline">새 계정 만들기</RouterLink>
            <template v-else>
              <RouterLink v-if="!route.meta.guestOnly" :to="{ name: 'local-signup', query: continuation }" class="join-link">회원가입</RouterLink>
              <RouterLink :to="{ name: 'login', query: continuation }" class="button primary">로그인</RouterLink>
            </template>
          </div>
        </div>
      </nav>
    </header>
    <div class="app-layout" :class="{ anonymous: route.meta.guestOnly }">
      <main ref="content" id="team-content" class="app-content" tabindex="-1">
        <p v-if="auth.notice && !auth.member && !route.meta.guestOnly" class="message" role="status">{{ auth.notice }}</p>
        <nav v-if="admin && route.meta.adminOnly && route.name !== 'admin'" class="operations" aria-label="관리 메뉴">
          <RouterLink to="/admin" class="text-link">관리자 홈</RouterLink>
          <RouterLink to="/admin/reports" class="text-link">신고 관리</RouterLink>
          <RouterLink to="/admin/restrictions" class="text-link">계정·공고 제한 관리</RouterLink>
        </nav>
        <p v-if="memberNavigation && auth.member?.status === 'RESTRICTED'" class="message" role="status">
          현재 계정은 거래 제한 상태라 새 공고 등록과 지원, 선정 요청을 할 수 없어요.
          <RouterLink to="/my-projects" class="text-link">내 프로젝트</RouterLink>에서 기존 업무와 이력을 확인할 수 있어요.
        </p>
        <RouterView v-if="route.meta.public || auth.member" :key="route.meta.guestOnly ? route.fullPath : [route.fullPath, auth.member?.memberId, auth.member?.accountType].join('|')" />
      </main>
    </div>
    <dialog ref="logoutDialog" class="modal" @keydown.tab="cycleDialog" aria-labelledby="logout-title" @cancel="busy && $event.preventDefault()"><div class="page-head"><h2 id="logout-title">로그아웃 범위 선택</h2><button :disabled="busy" @click="logoutDialog?.close()" aria-label="닫기"><X :size="20" aria-hidden="true"/></button></div><form class="fields" @submit.prevent="logout"><p>어디에서 로그아웃할지 선택해 주세요.</p><label class="radio-option"><input v-model="scope" type="radio" value="CURRENT" name="logout-scope" required><span><strong>이 로그인에서만</strong><small>다른 기기의 로그인은 유지합니다.</small></span></label><label class="radio-option"><input v-model="scope" type="radio" value="ALL" name="logout-scope" required><span><strong>모든 로그인에서</strong><small>다른 기기에서도 다시 로그인해야 합니다.</small></span></label><button type="submit" class="primary" :disabled="busy || !scope">{{ busy ? '로그아웃 중…' : '선택한 범위에서 로그아웃' }}</button></form></dialog>
  </div>
</template>

<style scoped>
.operations { display: flex; flex-wrap: wrap; gap: 0 18px; margin-bottom: 14px; }
.operations .router-link-active { color: var(--ink); font-weight: 750; text-decoration: none; }
@media (max-width: 480px) {
  .team-app .service-row .public-links { gap: 8px; }
  .team-app .service-row .guide-link { display: none; }
}
@media (max-width: 395px) {
  .team-app .service-row:has(.public-links) .wordmark { min-height: 44px; }
  .team-app .service-row .public-links { flex-grow: 1; justify-content: space-between; gap: 5px; }
}
</style>

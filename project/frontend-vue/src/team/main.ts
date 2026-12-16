import { createApp } from 'vue'
import { createPinia } from 'pinia'
import { createRouter, createWebHashHistory } from 'vue-router'
import 'pretendard/dist/web/variable/pretendardvariable-dynamic-subset.css'
import '../review/review.css'
import './account.css'
import './team.css'
import './gallery.css'
import './workspace.css'
import './navigation.css'
import TeamApp from './TeamApp.vue'
import { useAuthStore } from './auth-store'
import { consumeEntry, dashboard, nextQuery, returnPath } from './navigation'
const url = new URL(window.location.href)
const callback = url.searchParams.get('social')
let pendingEntry = consumeEntry()
if (callback) {
  url.searchParams.delete('social')
  const query = new URLSearchParams()
  if (callback !== 'signup') query.set('social', callback)
  if (pendingEntry) query.set('next', pendingEntry)
  pendingEntry = undefined
  url.hash = (callback === 'signup' ? '/signup' : '/login') + (query.size ? '?' + query : '')
  window.history.replaceState(window.history.state, '', url)
}
const pinia = createPinia()
const guestOnly = { public: true, guestOnly: true }
const router = createRouter({ history: createWebHashHistory(), scrollBehavior: to =>
  to.name === 'landing' && to.hash === '#guide' ? { el: '#guide', top: 20 } : { top: 0 }, routes: [
  { path: '/', name: 'landing', component: () => import('./pages/PublicHomePage.vue'), meta: { public: true } },
  { path: '/login', name: 'login', component: () => import('./pages/LoginPage.vue'), meta: guestOnly },
  { path: '/signup', name: 'signup', component: () => import('./TeamSignup.vue'), props: { local: false }, meta: guestOnly },
  { path: '/mypage', name: 'mypage', component: () => import('./MyPage.vue') },
  { path: '/intake', name: 'intake', component: () => import('./TeamIntake.vue') },
  { path: '/recruitment', name: 'recruitment', component: () => import('./Recruitment.vue'), props: { mode: 'browse' }, meta: { public: true } },
  { path: '/applications', name: 'applications', component: () => import('./Recruitment.vue'), props: { mode: 'applied' } },
  { path: '/requests', name: 'support-requests', component: () => import('./pages/SupportRequestsPage.vue') },
  { path: '/profile', name: 'profile', component: () => import('./TeamProfile.vue') },
  { path: '/developers/:memberId(\\d+)', name: 'developer-portfolio', component: () => import('./pages/DeveloperPortfolioPage.vue') },
  { path: '/selected-contract/:id', name: 'selected-contract', component: () => import('./InitialContract.vue') },
  { path: '/initial-contract/:id', name: 'initial-contract', component: () => import('./InitialContract.vue') },
  { path: '/register', name: 'local-signup', alias: '/signup/local', component: () => import('./pages/RegisterPage.vue'), meta: guestOnly },
  { path: '/home', name: 'home', component: () => import('./pages/HomePage.vue') },
  { path: '/admin', name: 'admin', component: () => import('./pages/AdminPage.vue'), meta: { adminOnly: true } },
  { path: '/postings', name: 'postings', component: () => import('./pages/PostingsPage.vue') },
  { path: '/postings/new', name: 'posting-create', component: () => import('./pages/CreatePostingPage.vue') },
  { path: '/postings/:id([1-9][0-9]{0,18})', name: 'posting-detail', component: () => import('./pages/PostingDetailPage.vue'), meta: { public: true } },
  { path: '/postings/:id/applications', name: 'posting-applicants', component: () => import('./Recruitment.vue'), props: { mode: 'posted' } },
  { path: '/postings/:id/recommendations', name: 'posting-recommendations', component: () => import('./recommendations/PostingRecommendationsPage.vue') },
  { path: '/notifications', name: 'notifications', component: () => import('./pages/NotificationsPage.vue') },
  { path: '/account', name: 'account', component: () => import('./pages/AccountPage.vue') },
  { path: '/change', alias: '/projects', name: 'projects', component: () => import('./TeamChange.vue') },
  { path: '/:pathMatch(.*)*', redirect: '/' },
] })
router.beforeEach(async to => {
  // Resolve legacy links even on query-only transitions (beforeEnter skips those).
  if (to.name === 'recruitment') {
    if (to.query.tab === 'applied') return { name: 'applications', query: { application: to.query.application } }
    if (to.query.tab === 'mine') {
      const id = to.query.posting
      return typeof id === 'string' && /^[1-9]\d{0,18}$/.test(id)
        ? { name: 'posting-applicants', params: { id } } : { name: 'postings' }
    }
  }
  const auth = useAuthStore(pinia)
  await auth.bootstrap()
  const fromProvider = pendingEntry
  pendingEntry = undefined
  if (auth.member?.accountType === 'USER' && fromProvider && to.name === 'landing' && !url.hash) return fromProvider
  if (!auth.member) {
    if (!to.meta.public) return { name: 'login', query: nextQuery(router, to.fullPath) }
    return
  }
  const type = auth.member.accountType
  if (to.meta.guestOnly) return returnPath(router, to.query.next) ?? dashboard(type)
  if (!to.meta.public && (type === 'ADMIN') !== !!to.meta.adminOnly) return dashboard(type)
})
const pageTitles: Record<string, string> = {
  '/': '서비스 홈', '/home': '내 작업', '/admin': '관리자', '/login': '로그인', '/register': '회원가입',
  '/signup/local': '회원가입', '/signup': '테스트 회원가입', '/account': '회원정보',
  '/postings': '내 공고', '/postings/new': '공고 작성', '/postings/:id': '공고 상세',
  '/notifications': '알림', '/change': '계약 및 검수', '/projects': '계약 및 검수',
  '/intake': '의뢰와 초대', '/profile': '개발자 프로필', '/mypage': '마이페이지',
  '/recruitment': '공고 탐색', '/applications': '내 지원', '/requests': '받은 지원 요청',
  '/developers/:memberId(\\d+)': '개발자 프로필', '/postings/:id/applications': '지원자 확인',
  '/postings/:id/recommendations': '공고별 개발자 추천', '/initial-contract/:id': '최초 계약 협의',
  '/selected-contract/:id': '선정 후 계약 협의',
}
router.afterEach(to => {
  const title = to.name === 'posting-detail' ? pageTitles['/postings/:id'] : pageTitles[to.matched.at(-1)?.path ?? '/']
  document.title = title ? '딸깍 | ' + title : '딸깍'
})
createApp(TeamApp).use(pinia).use(router).mount('#app')

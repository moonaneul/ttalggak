import { createApp } from 'vue'
import { createPinia } from 'pinia'
import { createRouter, createWebHashHistory } from 'vue-router'
import 'pretendard/dist/web/variable/pretendardvariable-dynamic-subset.css'
import '../review/review.css'
import './account.css'
import './team.css'
import './gallery.css'
import TeamApp from './TeamApp.vue'
import { useAuthStore } from './auth-store'
const url = new URL(window.location.href)
const callback = url.searchParams.get('social')
if (callback) {
  url.searchParams.delete('social')
  url.hash = callback === 'signup' ? '/signup' : '/login?' + new URLSearchParams({ social: callback })
  window.history.replaceState(window.history.state, '', url)
}
const pinia = createPinia()
const router = createRouter({ history: createWebHashHistory(), scrollBehavior: () => ({ top: 0 }), routes: [
  { path: '/login', name: 'login', component: () => import('./pages/LoginPage.vue'), meta: { access: 'guest' } },
  { path: '/signup', name: 'signup', component: () => import('./TeamSignup.vue'), props: { local: false }, meta: { access: 'guest' } },
  { path: '/mypage', name: 'mypage', component: () => import('./MyPage.vue') },
  { path: '/intake', name: 'intake', component: () => import('./TeamIntake.vue') },
  {
    path: '/recruitment', name: 'recruitment', component: () => import('./Recruitment.vue'), props: { mode: 'browse' }, meta: { access: 'public' },
    beforeEnter: to => {
      if (to.query.tab === 'applied') return { name: 'applications', query: { application: to.query.application } }
      if (to.query.tab === 'mine') {
        if (typeof to.query.posting === 'string') return { name: 'posting-applicants', params: { id: to.query.posting } }
        return { name: 'postings' }
      }
    },
  },
  { path: '/applications', name: 'applications', component: () => import('./Recruitment.vue'), props: { mode: 'applied' } },
  { path: '/reference-projects', name: 'reference-projects', component: () => import('./pages/ReferenceProjectsPage.vue'), meta: { access: 'public' } },
  { path: '/reference-projects/:id', name: 'reference-project', component: () => import('./pages/ReferenceProjectsPage.vue'), props: true, meta: { access: 'public' } },
  { path: '/applications/:applicationId(\\d+)/history', name: 'application-history', component: () => import('./pages/ApplicationHistoryPage.vue'), props: true },
  { path: '/requests', name: 'support-requests', component: () => import('./pages/SupportRequestsPage.vue') },
  { path: '/profile', name: 'profile', component: () => import('./TeamProfile.vue') },
  { path: '/developers', name: 'developer-directory', component: () => import('./pages/DeveloperDirectoryPage.vue') },
  { path: '/developers/:memberId(\\d+)', name: 'developer-portfolio', component: () => import('./pages/DeveloperPortfolioPage.vue') },
  { path: '/selected-contract/:id', name: 'selected-contract', component: () => import('./InitialContract.vue') },
  { path: '/initial-contract/:id', name: 'initial-contract', component: () => import('./InitialContract.vue') },
  { path: '/register', name: 'local-signup', alias: '/signup/local', component: () => import('./pages/RegisterPage.vue'), meta: { access: 'guest' } },
  { path: '/', name: 'home', component: () => import('./pages/HomePage.vue'), meta: { access: 'public' } },
  { path: '/my-projects', name: 'my-projects', alias: '/home', component: () => import('./pages/MyProjectsPage.vue') },
  { path: '/postings', name: 'postings', component: () => import('./pages/PostingsPage.vue') },
  { path: '/postings/new', redirect: { name: 'intake', query: { draft: 'new' } } },
  { path: '/postings/:id(\\d+)', name: 'posting-detail', component: () => import('./pages/PostingDetailPage.vue') },
  { path: '/postings/:id(\\d+)?/applications', name: 'posting-applicants', component: () => import('./Recruitment.vue'), props: { mode: 'posted' } },
  { path: '/postings/:id/recommendations', name: 'posting-recommendations', component: () => import('./recommendations/PostingRecommendationsPage.vue') },
  { path: '/notifications', component: () => import('./pages/NotificationsPage.vue') },
  { path: '/admin/reports', name: 'admin-reports', component: () => import('./pages/AdminReportsPage.vue'), meta: { access: 'admin' } },
  { path: '/admin/restrictions', name: 'admin-restrictions', component: () => import('./pages/AdminRestrictionsPage.vue'), meta: { access: 'admin' } },
  { path: '/account', component: () => import('./pages/AccountPage.vue') },
  { path: '/projects/:workspaceId(\\d+)/history', name: 'project-history', component: () => import('./pages/ProjectHistoryPage.vue'), props: true },
  { path: '/projects/:workspaceId(\\d+)/contracts/:version(\\d+)', name: 'contract-copy', component: () => import('./pages/ContractCopyPage.vue'), props: true },
  { path: '/change', alias: '/projects', name: 'projects', component: () => import('./TeamChange.vue') },
  { path: '/:pathMatch(.*)*', redirect: '/' },
] })
router.beforeEach(async to => {
  const auth = useAuthStore(pinia)
  await auth.bootstrap()
  if (to.meta.access !== 'guest' && to.meta.access !== 'public' && !auth.member) return { name: 'login', query: { next: to.fullPath } }
  if (to.meta.access === 'guest' && auth.member) return '/'
  const admin = auth.member?.accountType === 'ADMIN' && auth.member.status === 'ACTIVE'
  if (to.meta.access === 'admin' && !admin) return '/'
  if (admin && to.name === 'home') return { name: 'admin-reports' }
  if (to.name === 'home' && (to.query.archive === 'only' || typeof to.query.phase === 'string')) {
    return { name: 'my-projects', query: to.query }
  }
})
const pageTitles: Record<string, string> = {
  '/': '홈', '/my-projects': '내 프로젝트', '/login': '로그인', '/register': '회원가입',
  '/signup/local': '회원가입', '/signup': '테스트 회원가입', '/account': '회원정보',
  '/postings': '내 공고', '/postings/new': '공고 작성', '/postings/:id(\\d+)': '공고 상세',
  '/notifications': '알림', '/change': '프로젝트 작업 공간', '/projects': '프로젝트 작업 공간',
  '/admin/reports': '공고 신고 관리',
  '/admin/restrictions': '계정·공고 제한 관리',
  '/intake': '의뢰 초안', '/profile': '개발자 프로필', '/mypage': '내 할 일',
  '/recruitment': '공고 탐색', '/applications': '내 지원', '/requests': '받은 지원 요청',
  '/reference-projects': '과거 사업 참고 사례', '/reference-projects/:id': '참고 사례 상세',
  '/developers': '개발자 탐색', '/developers/:memberId(\\d+)': '개발자 프로필', '/postings/:id(\\d+)?/applications': '지원자 확인',
  '/postings/:id/recommendations': '공고별 개발자 추천', '/initial-contract/:id': '최초 계약 협의',
  '/selected-contract/:id': '선정 후 계약 협의',
  '/applications/:applicationId(\\d+)/history': '지원서 제출 이력',
  '/projects/:workspaceId(\\d+)/history': '프로젝트 진행 이력',
  '/projects/:workspaceId(\\d+)/contracts/:version(\\d+)': '확정 계약 사본',
}
router.afterEach(to => {
  let title = pageTitles[to.matched.at(-1)?.path ?? '/']
  if (to.name === 'intake') {
    if (to.query.box === 'sent') title = '보낸 초대'
    else if (to.query.box === 'received' || to.query.invitation || to.query.section === 'invitations') title = '받은 초대'
  }
  if (to.name === 'support-requests' && to.query.box === 'sent') title = '보낸 지원 요청'
  document.title = title ? '딸깍 | ' + title : '딸깍'
})
createApp(TeamApp).use(pinia).use(router).mount('#app')

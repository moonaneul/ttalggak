import { teamRoutes } from './routes'
import { createApp } from 'vue'
import { createPinia } from 'pinia'
import { createRouter, createWebHashHistory } from 'vue-router'
import 'pretendard/dist/web/variable/pretendardvariable-dynamic-subset.css'
import '../review/review.css'
import './account.css'
import './team.css'
import './gallery.css'
import './workflow.css'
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
const router = createRouter({ history: createWebHashHistory(), scrollBehavior: () => ({ top: 0 }), routes: teamRoutes })
router.beforeEach(async to => {
  const auth = useAuthStore(pinia)
  await auth.bootstrap()
  if (to.meta.access !== 'guest' && to.meta.access !== 'public' && !auth.member) return { name: 'login', query: { next: to.fullPath } }
  if (to.meta.access === 'guest' && auth.member) return '/'
  const admin = auth.member?.accountType === 'ADMIN' && auth.member.status === 'ACTIVE'
  if (to.meta.access === 'admin' && !admin) return '/'
  if (admin && (to.name === 'home' || to.name === 'dashboard')) return { name: 'admin-reports' }
  if (to.name === 'home' && (to.query.archive === 'only' || typeof to.query.phase === 'string')) {
    return { name: 'my-projects', query: to.query }
  }
})
const pageTitles: Record<string, string> = {
  '/': '홈', '/dashboard': '내 대시보드', '/my-projects': '내 프로젝트', '/login': '로그인', '/register': '회원가입',
  '/signup/local': '회원가입', '/signup': '회원가입', '/account': '회원정보',
  '/postings': '내 공고', '/postings/new': '공고 작성', '/postings/:id(\\d+)': '공고 상세',
  '/notifications': '알림', '/change': '프로젝트 작업 공간', '/projects': '프로젝트 작업 공간',
  '/admin/reports': '공고 신고 관리',
  '/admin/restrictions': '계정·공고 제한 관리',
  '/intake': '의뢰 초안', '/profile': '개발자 프로필', '/mypage': '내 할 일',
  '/recruitment': '공고 탐색', '/applications': '내 지원', '/requests': '받은 지원 요청',
  '/developers': '개발자 탐색', '/developers/:memberId(\\d+)': '개발자 프로필', '/postings/:id(\\d+)?/applications': '지원자 확인',
  '/postings/:id/recommendations': '공고별 개발자 추천', '/initial-contract/:id': '최초 계약 협의',
  '/selected-contract/:id': '선정 후 계약 협의',
  '/applications/:applicationId(\\d+)/history': '지원서 제출 이력',
  '/projects/:workspaceId(\\d+)/history': '프로젝트 진행 이력',
  '/projects/:workspaceId(\\d+)/contracts/:version(\\d+)': '확정 계약 사본',
}
router.afterEach(to => {
  let title = to.meta.title ?? pageTitles[to.matched.at(-1)?.path ?? '/']
  if (to.name === 'intake') {
    if (to.query.box === 'sent') title = '보낸 초대'
    else if (to.query.box === 'received' || to.query.invitation || to.query.section === 'invitations') title = '받은 초대'
  }
  if (to.name === 'support-requests' && to.query.box === 'sent') title = '보낸 지원 요청'
  document.title = title ? '딸깍 | ' + title : '딸깍'
})
createApp(TeamApp).use(pinia).use(router).mount('#app')

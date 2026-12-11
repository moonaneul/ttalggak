import { createApp } from 'vue'
import { createRouter, createWebHashHistory } from 'vue-router'
import 'pretendard/dist/web/variable/pretendardvariable-dynamic-subset.css'
import '../review/review.css'
import './account.css'
import TeamShell from './TeamShell.vue'
import TeamChange from './TeamChange.vue'
import TeamLogin from './TeamLogin.vue'
import TeamSignup from './TeamSignup.vue'
import MyPage from './MyPage.vue'
import TeamProfile from './TeamProfile.vue'
import Recruitment from './Recruitment.vue'
import TeamIntake from './TeamIntake.vue'
import InitialContract from './InitialContract.vue'
import { ApiError, currentMember } from './change-api'

const url = new URL(window.location.href)
const callback = url.searchParams.get('social')
if (callback) {
  url.searchParams.delete('social')
  url.hash = callback === 'signup' ? '/signup' : '/login?' + new URLSearchParams({ social: callback })
  window.history.replaceState(window.history.state, '', url)
}

const router = createRouter({
  history: createWebHashHistory(),
  scrollBehavior: () => ({ top: 0 }),
  routes: [
    { path: '/', redirect: { name: 'login' } },
    { path: '/login', name: 'login', component: TeamLogin, meta: { title: '로그인' } },
    { path: '/signup', name: 'signup', component: TeamSignup, props: { local: false }, meta: { title: '소셜 회원가입' } },
    { path: '/signup/local', name: 'local-signup', component: TeamSignup, props: { local: true }, meta: { title: '일반 회원가입' } },
    { path: '/mypage', name: 'mypage', component: MyPage, meta: { title: '마이페이지', requiresMember: true } },
    { path: '/profile', name: 'profile', component: TeamProfile, meta: { title: '개발자 프로필', requiresMember: true } },
    { path: '/recruitment', name: 'recruitment', component: Recruitment, meta: { title: '공개 모집', requiresMember: true } },
    { path: '/selected-contract/:id', name: 'selected-contract', component: InitialContract, meta: { title: '선정 후 계약 협의', requiresMember: true } },
    { path: '/intake', name: 'intake', component: TeamIntake, meta: { title: '의뢰와 초대', requiresMember: true } },
    { path: '/initial-contract/:id', name: 'initial-contract', component: InitialContract, meta: { title: '최초 계약 협의', requiresMember: true } },
    { path: '/projects', name: 'projects', component: TeamChange, meta: { title: '계약 변경 비교', requiresMember: true } },
    { path: '/:catchAll(.*)', redirect: '/' },
  ],
})

router.beforeEach(async to => {
  if (!to.meta.requiresMember) return
  try {
    await currentMember()
  } catch (cause) {
    if (cause instanceof ApiError && cause.status === 401) {
      return { name: 'login', query: { next: String(to.name ?? 'mypage') } }
    }
  }
})
router.afterEach(to => { document.title = '딸깍 | ' + String(to.meta.title ?? '') })

createApp(TeamShell).use(router).mount('#app')

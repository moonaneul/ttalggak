import { createApp } from 'vue'
import { createRouter, createWebHashHistory } from 'vue-router'
import 'pretendard/dist/web/variable/pretendardvariable-dynamic-subset.css'
import '../review/review.css'
import './account.css'
import TeamShell from './TeamShell.vue'
import TeamChange from './TeamChange.vue'
import TeamLogin from './TeamLogin.vue'
import SocialSignup from './SocialSignup.vue'
import MyPage from './MyPage.vue'
import { ApiError, currentMember } from './change-api'

const url = new URL(window.location.href)
const callback = url.searchParams.get('social')
if (callback) {
  url.searchParams.delete('social')
  window.history.replaceState(window.history.state, '', url)
}

const router = createRouter({
  history: createWebHashHistory(),
  scrollBehavior: () => ({ top: 0 }),
  routes: [
    { path: '/', redirect: callback === 'signup' ? '/signup' : {
      name: 'login', query: callback ? { social: callback } : {},
    } },
    { path: '/login', name: 'login', component: TeamLogin, meta: { title: '로그인' } },
    { path: '/signup', name: 'signup', component: SocialSignup, meta: { title: '회원가입' } },
    { path: '/mypage', name: 'mypage', component: MyPage, meta: { title: '마이페이지', requiresMember: true } },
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
      return { name: 'login', query: { next: to.name === 'projects' ? 'projects' : 'mypage' } }
    }
  }
})
router.afterEach(to => { document.title = '딸깍 | ' + String(to.meta.title ?? '') })

createApp(TeamShell).use(router).mount('#app')

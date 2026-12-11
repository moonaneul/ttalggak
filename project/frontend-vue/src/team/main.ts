import { createApp } from 'vue'
import { createPinia } from 'pinia'
import { createRouter, createWebHashHistory } from 'vue-router'
import 'pretendard/dist/web/variable/pretendardvariable-dynamic-subset.css'
import '../review/review.css'
import './account.css'
import './team.css'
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
  { path: '/login', name: 'login', component: () => import('./pages/LoginPage.vue'), meta: { public: true } },
  { path: '/signup', name: 'signup', component: () => import('./TeamSignup.vue'), props: { local: false }, meta: { public: true } },
  { path: '/mypage', name: 'mypage', component: () => import('./MyPage.vue') },
  { path: '/intake', name: 'intake', component: () => import('./TeamIntake.vue') },
  { path: '/recruitment', name: 'recruitment', component: () => import('./Recruitment.vue') },
  { path: '/profile', name: 'profile', component: () => import('./TeamProfile.vue') },
  { path: '/selected-contract/:id', name: 'selected-contract', component: () => import('./InitialContract.vue') },
  { path: '/initial-contract/:id', name: 'initial-contract', component: () => import('./InitialContract.vue') },
  { path: '/register', name: 'local-signup', alias: '/signup/local', component: () => import('./pages/RegisterPage.vue'), meta: { public: true } },
  { path: '/', alias: '/home', component: () => import('./pages/HomePage.vue') },
  { path: '/postings', component: () => import('./pages/PostingsPage.vue') },
  { path: '/postings/new', component: () => import('./pages/CreatePostingPage.vue') },
  { path: '/postings/:id', component: () => import('./pages/PostingDetailPage.vue') },
  { path: '/notifications', component: () => import('./pages/NotificationsPage.vue') },
  { path: '/account', component: () => import('./pages/AccountPage.vue') },
  { path: '/change', alias: '/projects', name: 'projects', component: () => import('./TeamChange.vue') },
  { path: '/:pathMatch(.*)*', redirect: '/' },
] })
router.beforeEach(async to => {
  const auth = useAuthStore(pinia)
  await auth.bootstrap()
  if (!to.meta.public && !auth.member) return { name: 'login', query: { next: String(to.name ?? '') } }
  if (to.meta.public && auth.member) return '/'
})
createApp(TeamApp).use(pinia).use(router).mount('#app')

import type { RouteRecordRaw } from 'vue-router'
import { teamMenu, type TeamMenuItem } from './navigation'

declare module 'vue-router' {
  interface RouteMeta {
    access?: 'guest' | 'public' | 'admin'
    public?: boolean
    title?: string
    menu?: TeamMenuItem
  }
}

const menu = (item: TeamMenuItem, title: string = teamMenu[item].title) => ({ menu: item, title })
export const teamRoutes: RouteRecordRaw[] = [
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
  { path: '/reference-projects/:id?', redirect: '/recruitment' },
  { path: '/applications/:applicationId(\\d+)/history', name: 'application-history', component: () => import('./pages/ApplicationHistoryPage.vue'), props: true },
  { path: '/requests', name: 'support-requests', component: () => import('./pages/SupportRequestsPage.vue') },
  { path: '/profile', name: 'profile', component: () => import('./TeamProfile.vue') },
  { path: '/developers', name: 'developer-directory', component: () => import('./pages/DeveloperDirectoryPage.vue') },
  { path: '/developers/:memberId(\\d+)', name: 'developer-portfolio', component: () => import('./pages/DeveloperPortfolioPage.vue') },
  { path: '/selected-contract/:id', name: 'selected-contract', component: () => import('./InitialContract.vue') },
  { path: '/initial-contract/:id', name: 'initial-contract', component: () => import('./InitialContract.vue') },
  { path: '/register', name: 'local-signup', alias: '/signup/local', component: () => import('./pages/RegisterPage.vue'), meta: { access: 'guest' } },
  { path: '/', name: 'home', component: () => import('./pages/HomePage.vue'), meta: { access: 'public' } },
  { path: '/my-work', name: 'my-work', component: () => import('./pages/ActorHomePage.vue') },
  { path: '/dashboard', name: 'dashboard', component: () => import('./pages/DashboardPage.vue') },
  { path: '/my-projects', name: 'my-projects', alias: '/home', component: () => import('./pages/MyProjectsPage.vue') },
  { path: '/postings', name: 'postings', component: () => import('./pages/PostingsPage.vue') },
  { path: '/postings/new', redirect: { name: 'intake', query: { draft: 'new' } } },
  { path: '/postings/:id(\\d+)', name: 'posting-detail', component: () => import('./pages/PostingDetailPage.vue') },
  { path: '/postings/:id(\\d+)?/applications', name: 'posting-applicants', component: () => import('./Recruitment.vue'), props: { mode: 'posted' } },
  { path: '/postings/:id/recommendations', name: 'posting-recommendations', component: () => import('./recommendations/PostingRecommendationsPage.vue') },
  { path: '/notifications', name: 'notifications', component: () => import('./pages/NotificationsPage.vue') },
  { path: '/admin', name: 'admin', component: () => import('./pages/AdminPage.vue'), meta: { access: 'admin', title: '관리자 홈' } },
  { path: '/admin/reports', name: 'admin-reports', component: () => import('./pages/AdminReportsPage.vue'), meta: { access: 'admin' } },
  { path: '/admin/restrictions', name: 'admin-restrictions', component: () => import('./pages/AdminRestrictionsPage.vue'), meta: { access: 'admin' } },
  { path: '/account', name: 'account', component: () => import('./pages/AccountPage.vue') },
  { path: '/projects/:workspaceId(\\d+)/history', name: 'project-history', component: () => import('./pages/ProjectHistoryPage.vue'), props: true },
  { path: '/projects/:workspaceId(\\d+)/contracts/:version(\\d+)', name: 'contract-copy', component: () => import('./pages/ContractCopyPage.vue'), props: true },
  { path: '/change', alias: '/projects', name: 'projects', component: () => import('./TeamChange.vue') },
  { path: '/invitations/sent', name: 'sent-invitations', component: () => import('./pages/DirectInvitationsPage.vue'), props: { box: 'SENT' }, meta: menu('sent-invitations') },
  { path: '/invitations/received', name: 'received-invitations', component: () => import('./pages/DirectInvitationsPage.vue'), props: { box: 'RECEIVED' }, meta: menu('received-invitations') },
  { path: '/:pathMatch(.*)*', redirect: '/' },
]
const menuByRoute: Record<string, TeamMenuItem> = {
  home: 'home', 'my-work': 'my-work', dashboard: 'dashboard', mypage: 'mypage', 'my-projects': 'my-projects', projects: 'my-projects',
  'project-history': 'my-projects', 'contract-copy': 'my-projects', 'initial-contract': 'my-projects', 'selected-contract': 'my-projects',
  notifications: 'notifications', account: 'account', intake: 'intake', postings: 'postings',
  'posting-detail': 'postings', 'posting-applicants': 'postings', 'posting-recommendations': 'postings',
  recruitment: 'recruitment', applications: 'applications', 'application-history': 'applications',
  'support-requests': 'support-requests', profile: 'profile', 'developer-directory': 'developer-directory',
}
for (const route of teamRoutes) {
  const key = menuByRoute[String(route.name)]
  if (key) route.meta = { ...route.meta, menu: key }
}

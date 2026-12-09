import { createApp } from 'vue'
import { createRouter, createWebHashHistory } from 'vue-router'
import 'pretendard/dist/web/variable/pretendardvariable-dynamic-subset.css'
import './review.css'
import Workspace from './Workspace.vue'
import Home from './Home.vue'
import Consult from './Consult.vue'
import Developers from './Developers.vue'
import Analysis from './Analysis.vue'
import { inJourney, journey, participant, stages, type Stage } from './journey'
import './journey.css'

const router = createRouter({
  history: createWebHashHistory(),
  scrollBehavior: () => ({ top: 0 }),
  routes: [
    { path: '/', component: Home },
    { path: '/consult', component: Consult },
    { path: '/developers', component: Developers },
    { path: '/analysis', component: Analysis },
    ...(inJourney ? [
      { path: '/posting', component: () => import('./Posting.vue') },
      { path: '/offer', component: () => import('./Proposals.vue'), props: { compare: false } },
      { path: '/compare', component: () => import('./Proposals.vue'), props: { compare: true } },
      { path: '/contract', component: () => import('./Agreements.vue'), props: { change: false } },
      { path: '/project', component: () => import('./Project.vue') },
      { path: '/amend', component: () => import('./Agreements.vue'), props: { change: true } },
      { path: '/delivery', component: () => import('./Delivery.vue'), props: { inspection: false } },
      { path: '/inspection', component: () => import('./Delivery.vue'), props: { inspection: true } },
      { path: '/payment', component: () => import('./Payment.vue') },
      { path: '/browse', component: () => import('./Browse.vue') },
      { path: '/guide', component: () => import('./Browse.vue'), props: { guide: true } },
    ] : []),
    { path: '/:catchAll(.*)', redirect: '/' },
  ],
})

router.beforeEach(to => {
  if (!inJourney) return
  if (to.path === '/developers') return
  const index = stages.indexOf(to.path as Stage)
  if (journey.candidate && index >= stages.indexOf('/contract') && !participant()) return '/developers'
  if (index > journey.unlocked) return journey.current
})

createApp(Workspace).use(router).mount('#app')

import { nextTick, onUnmounted, watch, type Ref } from 'vue'
import { onBeforeRouteLeave } from 'vue-router'
import { useAuthStore } from '../auth-store'
import type { Recommendation } from './matching-api'

// Only remember the outgoing page controls for a direct round trip. Never cache
// a profile, a response, or an invitation. A new login replaces the actor object.
type Position = {
  actor: WeakRef<NonNullable<ReturnType<typeof useAuthStore>['member']>>
  posting: string
  run: string
  target: string
  query: string
  filter: string
  expanded: string[]
  y: number
}
let previous: Position | undefined

export function leavePortfolio(destination: unknown, posting: unknown) {
  if (destination !== 'posting-recommendations' || previous?.posting !== posting) previous = undefined
}

export function useCandidateReturn(posting: string, result: Ref<Recommendation | undefined>, query: Ref<string>, filter: Ref<string>) {
  const auth = useAuthStore()
  const position = previous
  previous = undefined
  let disposed = false
  onUnmounted(() => { disposed = true })
  onBeforeRouteLeave(to => {
    const run = result.value?.job?.aiRunId
    const target = String(to.params.memberId)
    if (!auth.member || !run || to.query.source === 'lookup' || to.name !== 'developer-portfolio' || to.query.posting !== posting ||
        !result.value?.developers.some(d => d.memberId === target)) return
    const expanded = [...document.querySelectorAll<HTMLDetailsElement>('.candidate details.portfolios[open]')].map(el => el.id)
    previous = { actor: new WeakRef(auth.member), posting, run, target, query: query.value, filter: filter.value, expanded, y: window.scrollY }
  })
  if (!position || !auth.member || position.actor.deref() !== auth.member || position.posting !== posting) return
  watch(result, async value => {
    if (value?.job?.status !== 'SUCCEEDED' || position.run !== value.job.aiRunId ||
        !value.developers.some(d => d.memberId === position.target)) return
    query.value = position.query
    filter.value = position.filter
    await nextTick()
    if (disposed || auth.member !== position.actor.deref()) return
    const link = document.getElementById('portfolio-' + position.target)
    if (!link) return
    for (const detailId of position.expanded) {
      const panel = document.getElementById(detailId)
      if (panel instanceof HTMLDetailsElement) panel.open = true
    }
    window.scrollTo({ top: position.y, behavior: 'instant' })
    link.focus({ preventScroll: true })
    const rect = link.getBoundingClientRect()
    if (rect.top < 0 || rect.bottom > window.innerHeight) link.scrollIntoView({ block: 'center' })
  }, { flush: 'post', once: true })
}

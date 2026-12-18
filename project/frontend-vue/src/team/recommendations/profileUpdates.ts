import { request } from '../session-api-client'
import { onMounted, onUnmounted } from 'vue'

// A message is only an invalidation hint. All display data and permission decisions
// come from a new API response, including after a browser back/forward cache restore.
const channel = 'ddalkkak-profile-changed'
export function notifyProfileChange() {
  try {
    const bus = new BroadcastChannel(channel)
    bus.postMessage('refresh')
    bus.close()
  } catch { /* Tabs with messaging disabled revalidate on return. */ }
}
// A withdrawal from a different signed-in browser cannot reach BroadcastChannel.
// Revalidate visible public data, never start a model job or fetch a hidden tab.
export function onProfileReturn(update: () => void, revalidate: () => void) {
  let timer: ReturnType<typeof setInterval> | undefined
  function checkVisible() {
    if (document.visibilityState === 'visible') revalidate()
  }
  let bus: BroadcastChannel | undefined
  function visible() {
    if (document.visibilityState === 'visible') update()
  }
  function restored(event: PageTransitionEvent) {
    if (event.persisted) update()
  }
  onMounted(() => {
    timer = setInterval(checkVisible, 5000)
    window.addEventListener('focus', checkVisible)
    document.addEventListener('visibilitychange', visible)
    window.addEventListener('pageshow', restored)
    try {
      bus = new BroadcastChannel(channel)
      bus.onmessage = visible
    } catch { /* Optional same-origin tab notification. */ }
  })
  onUnmounted(() => {
    clearInterval(timer)
    window.removeEventListener('focus', checkVisible)
    bus?.close()
    document.removeEventListener('visibilitychange', visible)
    window.removeEventListener('pageshow', restored)
  })
}

// Check only IDs already shown in this tab. A response cannot grant access:
// a newly visible row must still be fetched through the normal authorized API.
export function watchPublicVersions(ids: () => string[], apply: (visible: Map<string, number>) => void) {
  let current: AbortController | undefined
  let timer: ReturnType<typeof setInterval>
  function cancel() { current?.abort(); current = undefined }
  async function check() {
    if (document.visibilityState !== 'visible' || current) return
    const requested = [...new Set(ids())]
    if (!requested.length) return
    const snapshot = requested.join(',')
    const controller = new AbortController()
    current = controller
    const unchanged = () => !controller.signal.aborted && snapshot === [...new Set(ids())].join(',')
    try {
      const rows = await request<{ memberId: string; rowVersion: number }[]>(
        '/developer-profile-versions?ids=' + snapshot,
        { signal: AbortSignal.any([controller.signal, AbortSignal.timeout(1800)]) })
      if (unchanged()) apply(new Map(rows.map(row => [row.memberId, row.rowVersion])))
    } catch {
      if (unchanged()) apply(new Map())
    } finally {
      if (current === controller) current = undefined
    }
  }
  function visibility() { if (document.hidden) cancel(); else void check() }
  onMounted(() => {
    timer = setInterval(check, 800)
    document.addEventListener('visibilitychange', visibility)
    window.addEventListener('pagehide', cancel)
  })
  onUnmounted(() => {
    clearInterval(timer)
    cancel()
    document.removeEventListener('visibilitychange', visibility)
    window.removeEventListener('pagehide', cancel)
  })
}

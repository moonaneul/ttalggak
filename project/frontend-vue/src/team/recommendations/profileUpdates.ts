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
export function onProfileReturn(update: () => void) {
  let bus: BroadcastChannel | undefined
  function visible() {
    if (document.visibilityState === 'visible') update()
  }
  function restored(event: PageTransitionEvent) {
    if (event.persisted) update()
  }
  onMounted(() => {
    document.addEventListener('visibilitychange', visible)
    window.addEventListener('pageshow', restored)
    try {
      bus = new BroadcastChannel(channel)
      bus.onmessage = visible
    } catch { /* Optional same-origin tab notification. */ }
  })
  onUnmounted(() => {
    bus?.close()
    document.removeEventListener('visibilitychange', visible)
    window.removeEventListener('pageshow', restored)
  })
}

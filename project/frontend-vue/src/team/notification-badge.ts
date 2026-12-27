import { onMounted, onUnmounted, provide, ref, watch, type InjectionKey } from 'vue'
import { notificationCount, notifications } from './policy-api'

export const noticeRead: InjectionKey<(count?: number) => void> = Symbol('noticeRead')

export function useNotificationBadge(member: () => string | undefined) {
  const count = ref(0)
  let generation = 0

  async function refresh() {
    if (!member() || document.hidden) return
    const current = ++generation
    try {
      const result = await notificationCount()
      if (current !== generation) return
      if ('unreadCount' in result) {
        count.value = result.unreadCount
        return
      }
      // Older servers return the normal list. Stop once the badge reaches 99+.
      let page = result
      let total = 0
      const seen = new Set<string>()
      while (true) {
        total += page.items.filter(row => !row.readAt).length
        if (!page.nextCursor || total > 99) break
        if (seen.has(page.nextCursor)) return
        seen.add(page.nextCursor)
        page = await notifications(page.nextCursor)
        if (current !== generation) return
      }
      count.value = total
    } catch { /* Retry on focus or the next scheduled refresh. */ }
  }

  watch(member, (id, _, cleanup) => {
    ++generation
    count.value = 0
    if (!id) return
    void refresh()
    const timer = window.setInterval(refresh, 30000)
    cleanup(() => window.clearInterval(timer))
  }, { immediate: true, flush: 'sync' })
  onMounted(() => {
    window.addEventListener('focus', refresh)
    document.addEventListener('visibilitychange', refresh)
  })
  onUnmounted(() => {
    ++generation
    window.removeEventListener('focus', refresh)
    document.removeEventListener('visibilitychange', refresh)
  })
  provide(noticeRead, remaining => {
    ++generation
    count.value = remaining ?? Math.max(0, count.value - 1)
    if (remaining == null) void refresh()
  })
  return count
}

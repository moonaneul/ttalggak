import type { Router } from 'vue-router'

// A destination is a route in this app, never a URL or an authentication action.
export function returnPath(router: Router, value: unknown): string | undefined {
  if (typeof value !== 'string' || value.length > 2048 || !/^\/(?!\/)/.test(value)
    || /[\\#\u0000-\u001f]|%(?:2f|5c|0a|0d|00)/i.test(value.split('?')[0])) return
  try {
    const target = router.resolve(value)
    if (!target.name || target.meta.guestOnly || target.matched.some(record => record.redirect)) return
    return target.fullPath
  } catch { return }
}

export function nextQuery(router: Router, value: unknown) {
  const next = returnPath(router, value)
  return next ? { next } : {}
}

export function dashboard(accountType: string | undefined) {
  return accountType === 'ADMIN' ? '/admin' : '/home'
}

// The provider leaves this tab and returns without its hash. Carry only a
// known entry point or a public posting number. Never copy arbitrary queries,
// member details, private project identifiers or credentials into storage.
const socialKey = 'ddalkkak-public-return'
const entry = /^\/(?:home|intake|account|mypage|profile|notifications|applications|requests|postings(?:\/new)?|recruitment|postings\/[1-9]\d{0,18}(?:\?from=recruitment)?)$/
export function rememberEntry(router: Router, next: unknown) {
  try {
    sessionStorage.removeItem(socialKey)
    const path = returnPath(router, next)
    if (path && entry.test(path)) sessionStorage.setItem(socialKey, JSON.stringify([Date.now(), path]))
  } catch { /* The login flow also works with storage disabled. */ }
}
export function consumeEntry() {
  try {
    const data = sessionStorage.getItem(socialKey)
    sessionStorage.removeItem(socialKey)
    if (!data) return
    const [time, path] = JSON.parse(data)
    const age = Date.now() - time
    if (age >= 0 && age < 600000 && typeof path === 'string' && entry.test(path)) return path as string
  } catch { /* Ignore invalid or inaccessible tab state. */ }
}

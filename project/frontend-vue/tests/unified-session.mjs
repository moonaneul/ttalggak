// In-memory browser transport checks without a web server, credentials or real tokens.
import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
import ts from 'typescript'

const storage = new Map()
globalThis.sessionStorage = {
  getItem: key => storage.get(key), setItem: (key, value) => storage.set(key, value),
  removeItem: key => storage.delete(key),
}
globalThis.BroadcastChannel = undefined
const source = await readFile(new URL('../src/team/session-api-client.ts', import.meta.url), 'utf8')
const js = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2022 } }).outputText
const client = await import('data:text/javascript;base64,' + Buffer.from(js).toString('base64'))
const member = { memberId: '14', loginId: 'demo', nickname: 'test', accountType: 'USER', status: 'ACTIVE' }
const history = []
let cookie = true
globalThis.fetch = async (url, init) => {
  const path = url.slice('/api/v1'.length)
  const headers = new Headers(init.headers)
  history.push(path)
  const ok = data => Response.json({ data })
  if (path === '/auth-capabilities') return ok({ jwtAvailable: true })
  if (path === '/csrf') return ok({ headerName: 'X-CSRF-TOKEN', token: 'csrf' })
  if (path === '/members/me') return cookie || headers.has('Authorization') ? ok(member)
    : Response.json({ error: { code: 'AUTHENTICATION_REQUIRED' } }, { status: 401 })
  if (path === '/token-sessions/refresh') return ok({ accessToken: 'synthetic', expiresInSeconds: 30 })
  if (path === '/sessions/current?scope=CURRENT') { cookie = false; return ok(true) }
  if (path === '/social/links/start' || path === '/members/me/experiences/22') {
    if (cookie) assert.equal(headers.get('X-CSRF-TOKEN'), 'csrf')
    else assert.equal(headers.get('Authorization'), 'Bearer synthetic')
    if (path.endsWith('/22')) {
      assert.equal(headers.get('If-Match'), '"3"')
      assert.equal(headers.get('Idempotency-Key'), 'request-1')
    }
    return ok(true)
  }
  assert.fail(path)
}
for (const mode of ['cookie', 'jwt']) {
  assert.deepEqual(await client.restoreSession(), member)
  assert.equal(history.includes('/token-sessions/refresh'), mode === 'jwt')
  assert.equal(await client.mutate('/members/me/experiences/22', 'DELETE', undefined, 'request-1', 3), true)
  assert.equal(await client.mutate('/social/links/start', 'POST', { provider: 'naver' }), true)
  if (cookie) {
    await client.signOut('CURRENT')
    assert.equal(await client.restoreSession(), null)
    client.beginSocialLogin()
    cookie = true
    assert.deepEqual(await client.restoreSession(), member)
    assert.equal(history.includes('/token-sessions/refresh'), false)
    cookie = false
    client.clearSession()
  }
}
console.log('PASS cookie, OAuth after logout, JWT restore, CSRF, bearer, If-Match, idempotency')

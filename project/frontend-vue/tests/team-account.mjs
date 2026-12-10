import assert from 'node:assert/strict'
import { createRequire } from 'node:module'
import { fileURLToPath } from 'node:url'
import { createServer } from 'vite'

const require = createRequire(import.meta.url)
const { chromium } = require(process.env.DL_PLAYWRIGHT || 'playwright')
const server = await createServer({
  root: fileURLToPath(new URL('../', import.meta.url)),
  server: { host: '127.0.0.1', port: 0 },
})
await server.listen()

let browser
try {
  const origin = server.resolvedUrls.local[0]
  browser = await chromium.launch({ executablePath: process.env.DL_CHROME, headless: true })
  const page = await browser.newPage({ viewport: { width: 390, height: 820 } })
  let pending = false
  let member = null
  const errors = []
  page.on('pageerror', error => errors.push(error.message))

  await page.route('**/api/v1/**', async route => {
    const request = route.request()
    const path = new URL(request.url()).pathname
    const ok = data => route.fulfill({ json: { data } })
    if (path === '/api/v1/social/authorization/naver') {
      pending = true
      return route.fulfill({ status: 302, headers: { location: '/team/?social=signup' } })
    }
    if (path === '/api/v1/social/status') return ok({ kakaoEnabled: false, naverEnabled: true, pendingProvider: pending ? 'naver' : null })
    if (path === '/api/v1/members/me') {
      return member ? ok(member) : route.fulfill({ status: 401, json: { error: { code: 'AUTHENTICATION_REQUIRED' } } })
    }
    if (path === '/api/v1/registration-policy') {
      return ok({ terms: { version: 'terms-test', content: '테스트 약관' },
        privacy: { version: 'privacy-test', content: '테스트 개인정보처리방침' } })
    }
    if (path === '/api/v1/csrf') return ok({ headerName: 'X-CSRF-TOKEN', token: 'synthetic-csrf' })
    if (path === '/api/v1/social/signup') {
      assert.equal(request.headers()['x-csrf-token'], 'synthetic-csrf')
      assert.ok(pending)
      assert.deepEqual(request.postDataJSON(), { nickname: '테스트 회원', termsAgreed: true, privacyAgreed: true,
        termsVersion: 'terms-test', privacyVersion: 'privacy-test' })
      pending = false
      member = { nickname: '테스트 회원' }
      return ok(member)
    }
    if (path === '/api/v1/members/me/workspaces') {
      assert.ok(member)
      return ok({ items: [{ workspaceId: '1', title: '예약 프로젝트', mySide: 'CLIENT', currentRevisionId: '7',
        nextAction: { code: 'INSPECT', label: '납품 확인' } }], nextCursor: null })
    }
    if (path === '/api/v1/members/me/tasks') {
      assert.ok(member)
      return ok({ items: [{ scopeKind: 'WORKSPACE', scopeId: '1', title: '예약 프로젝트', mySide: 'CLIENT',
        myTasks: [{ code: 'INSPECT', label: '납품 확인' }],
        waitingForOther: [{ code: 'RECEIPT', label: '상대 수령 확인' }] }], nextCursor: null })
    }
    if (path === '/api/v1/sessions/current' && request.method() === 'DELETE') {
      assert.equal(request.headers()['x-csrf-token'], 'synthetic-csrf')
      member = null
      return ok({ loggedOut: true })
    }
    return route.fulfill({ status: 404, json: { error: { code: 'UNEXPECTED_ROUTE' } } })
  })

  await page.goto(origin)
  await page.getByRole('link', { name: '마이페이지', exact: true }).waitFor()
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
  await page.getByRole('link', { name: '로그인', exact: true }).click()
  await page.getByRole('heading', { name: '로그인', exact: true }).waitFor()
  assert.equal(await page.getByLabel('딸깍 닉네임').count(), 0)
  await page.getByRole('link', { name: '네이버로 계속하기' }).click()
  await page.waitForURL('**/team/#/signup')
  await page.reload()
  await page.getByRole('heading', { name: '네이버로 회원가입' }).waitFor()
  assert.equal(await page.getByLabel('비밀번호', { exact: true }).count(), 0)
  await page.getByLabel('딸깍 닉네임').fill('테스트 회원')
  await page.getByLabel('이용약관에 동의합니다.', { exact: true }).check()
  await page.getByLabel('개인정보처리방침에 동의합니다.', { exact: true }).check()
  await page.getByRole('button', { name: '가입하기' }).click()
  await page.waitForURL('**/team/#/mypage')
  await page.getByRole('heading', { name: '내 프로젝트' }).waitFor()
  await page.getByText('상대 수령 확인').waitFor()
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
  await page.getByRole('button', { name: '로그아웃' }).click()
  await page.getByRole('heading', { name: '로그인', exact: true }).waitFor()
  await page.goto(new URL('/team/#/mypage', origin).href)
  await page.waitForURL('**/team/#/login?next=mypage')
  assert.deepEqual(errors, [])
  console.log('TEAM_ACCOUNT_PASS: home links, separate signup, dashboard, logout, guest redirect')
} finally {
  if (browser) await browser.close()
  await server.close()
}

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
  let pending = null
  let member = null
  const accounts = new Map()
  let registrations = 0
  const errors = []
  page.on('pageerror', error => errors.push(error.message))

  await page.route('**/api/v1/**', async route => {
    const request = route.request()
    const path = new URL(request.url()).pathname
    const ok = data => route.fulfill({ json: { data } })
    const provider = /^\/api\/v1\/social\/authorization\/(naver|kakao)$/.exec(path)?.[1]
    if (provider) {
      member = accounts.get(provider) ?? null
      pending = member ? null : provider
      return route.fulfill({ status: 302, headers: { location: member ? '/team/' : '/team/?social=signup' } })
    }
    if (path === '/api/v1/auth-capabilities') return ok({ jwtAvailable: false })
    if (path === '/api/v1/social/status') return ok({ testSignupEnabled: true, kakaoEnabled: true, naverEnabled: true, pendingProvider: pending })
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
      const nickname = pending === 'naver' ? '네이버 테스트 회원' : '카카오 테스트 회원'
      assert.deepEqual(request.postDataJSON(), { nickname, termsAgreed: true, privacyAgreed: true,
        termsVersion: 'terms-test', privacyVersion: 'privacy-test' })
      member = { nickname, memberId: String(pending === 'naver' ? 1 : 2) }
      accounts.set(pending, member)
      pending = null
      registrations++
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
  await page.getByRole('heading', { name: '내 작업을 이어가세요', exact: true }).waitFor()
  assert.equal(await page.getByLabel('딸깍 닉네임').count(), 0)
  for (const [index, providerName] of ['네이버', '카카오'].entries()) {
    const providerLogin = page.getByRole('link', { name: `${providerName}로 로그인`, exact: true })
    await providerLogin.click()
    await page.waitForURL('**/team/#/signup')
    await page.reload()
    await page.getByRole('heading', { name: `${providerName}로 회원가입` }).waitFor()
    assert.equal(await page.getByLabel('비밀번호', { exact: true }).count(), 0)
    await page.getByLabel('딸깍 닉네임').fill(`${providerName} 테스트 회원`)
    await page.getByLabel('이용약관에 동의합니다.', { exact: true }).check()
    await page.getByLabel('개인정보처리방침에 동의합니다.', { exact: true }).check()
    await page.getByRole('button', { name: '가입하기' }).click()
    await page.waitForURL('**/team/#/mypage')
    await page.getByRole('heading', { name: '내 프로젝트' }).waitFor()
    await page.getByText('상대 수령 확인').waitFor()
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
    await page.getByRole('button', { name: '로그아웃', exact: true }).click()
    await page.getByLabel('이 로그인에서만').check()
    await page.getByRole('button', { name: '선택한 범위에서 로그아웃' }).click()
    await page.getByRole('heading', { name: '내 작업을 이어가세요', exact: true }).waitFor()

    await providerLogin.click()
    await page.getByRole('navigation', { name: '주요 메뉴' }).getByRole('link', { name: '마이페이지' }).click()
    await page.waitForURL('**/team/#/mypage')
    await page.getByText(`${providerName} 테스트 회원 님`).waitFor()
    assert.equal(registrations, index + 1)
    assert.equal(await page.getByLabel('딸깍 닉네임').count(), 0)
    await page.getByRole('button', { name: '로그아웃', exact: true }).click()
    await page.getByLabel('이 로그인에서만').check()
    await page.getByRole('button', { name: '선택한 범위에서 로그아웃' }).click()
    await page.getByRole('heading', { name: '내 작업을 이어가세요', exact: true }).waitFor()
  }
  await page.goto(new URL('/team/#/mypage', origin).href)
  await page.waitForURL(url => url.hash.startsWith('#/login?') &&
    new URLSearchParams(url.hash.split('?')[1]).get('next') === '/mypage')
  assert.deepEqual(errors, [])
  console.log('TEAM_ACCOUNT_PASS: home links, separate signup, repeat login for both providers, logout, guest redirect')
} finally {
  if (browser) await browser.close()
  await server.close()
}

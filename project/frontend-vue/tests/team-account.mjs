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
  const logoutScopes = []
  page.on('pageerror', error => errors.push(error.message))

  await page.route('**/api/v1/**', async route => {
    const request = route.request()
    const path = new URL(request.url()).pathname
    const ok = data => route.fulfill({ json: { data } })
    const provider = /^\/api\/v1\/social\/authorization\/(naver|kakao)$/.exec(path)?.[1]
    if (provider) {
      member = accounts.get(provider) ?? null
      pending = member ? null : provider
      const intent = new URL(request.url()).searchParams.get('intent')
      return route.fulfill({ status: 302, headers: {
        location: member ? '/team/' : intent === 'signup' ? '/team/?social=signup' : '/team/?social=not_registered',
      } })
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
      member = { nickname, memberId: String(pending === 'naver' ? 1 : 2),
        loginId: `fixture_${pending}`, accountType: 'USER', status: 'ACTIVE' }
      accounts.set(pending, member)
      pending = null
      registrations++
      return ok(member)
    }
    if (path === '/api/v1/members/me/security') return ok({ passwordChangeAvailable: true })
    if (path === '/api/v1/members/me/profile') return ok(null)
    if (path === '/api/v1/members/me/withdrawal') return ok({ activeWorkspaces: [] })
    if (path === '/api/v1/developer-profile-policy') return ok({ version: 'fixture' })
    if (path === '/api/v1/postings') return ok({ items: [], nextCursor: null })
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
      logoutScopes.push(new URL(request.url()).searchParams.get('scope'))
      member = null
      return ok({ loggedOut: true })
    }
    return route.fulfill({ status: 404, json: { error: { code: 'UNEXPECTED_ROUTE' } } })
  })

  const heading = name => page.getByRole('heading', { name, exact: true })
  const button = name => page.getByRole('button', { name, exact: true })
  const accountMenu = nickname => page.locator('summary').filter({ hasText: nickname })
  const openAccountMenu = nickname => accountMenu(nickname).click()
  const logOutCurrent = async nickname => {
    await openAccountMenu(nickname)
    await button('로그아웃').click()
    await heading('로그인').waitFor()
  }

  await page.goto(new URL('/team/#/', origin).href)
  await page.getByRole('link', { name: '로그인', exact: true }).click()
  await heading('로그인').waitFor()
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
  assert.equal(await page.getByLabel('딸깍 닉네임').count(), 0)

  for (const [index, providerName] of ['네이버', '카카오'].entries()) {
    const nickname = `${providerName} 테스트 회원`
    const providerLogin = page.getByRole('link', { name: `${providerName}로 로그인`, exact: true })
    await providerLogin.click()
    await page.getByRole('link', { name: `${providerName}로 회원가입 이어가기`, exact: true }).click()
    await page.waitForURL('**/team/#/signup')
    await page.reload()
    await heading(`${providerName}로 회원가입 인증 완료`).waitFor()
    assert.equal(await page.getByLabel('비밀번호', { exact: true }).count(), 0)
    await page.getByLabel('딸깍 닉네임').fill(nickname)
    await page.getByLabel('이용약관에 동의합니다.', { exact: true }).check()
    await page.getByLabel('개인정보처리방침에 동의합니다.', { exact: true }).check()
    await button('가입하기').click()
    await page.waitForURL('**/team/#/mypage')
    await heading('내 할 일').waitFor()
    await page.getByText('상대 수령 확인', { exact: true }).waitFor()
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
    await logOutCurrent(nickname)

    await providerLogin.click()
    await page.getByRole('navigation', { name: '주요 메뉴' }).getByRole('link', { name: '내 할 일', exact: true }).click()
    await heading('내 할 일').waitFor()
    await accountMenu(nickname).waitFor()
    assert.equal(registrations, index + 1)
    assert.equal(await page.getByLabel('딸깍 닉네임').count(), 0)
    await openAccountMenu(nickname)
    await page.locator('details.account-menu').getByRole('link', { name: '회원정보', exact: true }).click()
    await button('모든 기기에서 로그아웃').click()
    const logoutDialog = page.getByRole('dialog', { name: '모든 기기에서 로그아웃할까요?' })
    await logoutDialog.getByRole('button', { name: '취소', exact: true }).click()
    await heading('회원정보').waitFor()
    assert.equal(logoutScopes.length, index * 2 + 1)
    await button('모든 기기에서 로그아웃').click()
    await logoutDialog.getByRole('button', { name: '모든 기기에서 로그아웃', exact: true }).click()
    await heading('로그인').waitFor()
  }
  assert.deepEqual(logoutScopes, ['CURRENT', 'ALL', 'CURRENT', 'ALL'])
  await page.goto(new URL('/team/#/mypage', origin).href)
  await page.waitForURL(url => url.hash.startsWith('#/login?') && new URLSearchParams(url.hash.split('?')[1]).get('next') === '/mypage')
  assert.deepEqual(errors, [])
  console.log('TEAM_ACCOUNT_PASS: social signup and repeat login, current logout, all-device logout and guest redirect')
} finally {
  if (browser) await browser.close()
  await server.close()
}

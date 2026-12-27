// Admin-only page rendering with synthetic HTTP, without granting a real account privileges.
import assert from 'node:assert/strict'
import { createRequire } from 'node:module'
import { createServer } from 'vite'

const { chromium } = createRequire(import.meta.url)(process.env.DL_PLAYWRIGHT || 'playwright')
const server = await createServer({ server: { host: '127.0.0.1', port: 5191, hmr: false } })
await server.listen()
const browser = await chromium.launch({ headless: true, executablePath: process.env.DL_CHROME || undefined })
try {
  for (const width of [1280, 390]) {
    const page = await browser.newPage({ viewport: { width, height: 900 } })
    const errors = [], calls = []
    page.on('pageerror', e => errors.push(e.message))
    page.setDefaultTimeout(8000)
    await page.route('**/api/v1/**', async route => {
      const { pathname, searchParams } = new URL(route.request().url())
      const ok = data => route.fulfill({ json: { data } })
      assert.equal(route.request().method(), 'GET')
      if (pathname.endsWith('/registration-policy')) {
        const policy = { version: 'demo', content: '합성 검증용' }
        return ok({ terms: policy, privacy: policy })
      }
      if (pathname.endsWith('/auth-capabilities')) return ok({ jwtAvailable: false })
      if (pathname.endsWith('/members/me')) return ok({ memberId: '7', nickname: '관리자', status: 'ACTIVE', accountType: 'ADMIN' })
      if (pathname.endsWith('/admin/reports')) {
        calls.push(searchParams.get('status'))
        return ok({ items: [], nextCursor: null })
      }
      if (pathname.endsWith('/admin/restrictions')) {
        assert.equal(searchParams.get('targetKind'), 'POSTING')
        assert.equal(searchParams.get('targetId'), '30')
        return ok({ targetKind: 'POSTING', targetId: '30', label: '공방 예약', status: 'ACTIVE', postingStatus: 'OPEN' })
      }
      errors.push(pathname)
      return route.abort()
    })
    const base = server.resolvedUrls.local[0] + 'team/#'
    await page.goto(base + '/')
    await page.waitForURL('**/#/admin/reports')
    const main = page.locator('main')
    await main.getByText('조건에 맞는 신고가 없어요.').waitFor()
    await main.locator('select').first().selectOption('RESOLVED')
    await page.waitForLoadState('networkidle')
    assert.deepEqual(calls, ['RECEIVED', 'RESOLVED'])
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1))
    await page.goto(base + '/admin/restrictions')
    await main.locator('select').first().selectOption('POSTING')
    const check = main.getByRole('button', { name: '대상 확인' })
    assert.ok(await check.isDisabled())
    await main.locator('input').first().fill('30')
    await check.click()
    await main.getByText('제한 없음', { exact: true }).waitFor()
    await main.getByRole('heading', { name: /공방 예약/ }).waitFor()
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1))
    assert.deepEqual(errors, [])
    console.log(width, 'PASS admin reports, filters, restriction lookup (mock HTTP)')
    await page.close()
  }
} finally {
  await browser.close()
  await server.close()
}

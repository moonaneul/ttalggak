import assert from 'node:assert/strict'
import { createRequire } from 'node:module'
import { createServer } from 'vite'

const chunks = []
for await (const chunk of process.stdin) chunks.push(chunk)
const fixture = JSON.parse(Buffer.concat(chunks))
const require = createRequire(import.meta.url)
const { chromium } = require(process.env.DL_PLAYWRIGHT || 'playwright')
const server = await createServer({ server: {
  host: '127.0.0.1', port: 0,
  proxy: { '/api': { target: fixture.javaOrigin } },
} })
await server.listen()
let browser
try {
  const origin = server.resolvedUrls.local[0]
  browser = await chromium.launch({ executablePath: process.env.DL_CHROME, headless: true })
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } })
  const errors = []
  page.on('pageerror', error => errors.push(error.message))
  const target = new URL('/team/', origin)
  target.hash = '/projects?' + new URLSearchParams({ workspace: fixture.workspaceId, section: fixture.inspectionId ? 'review' : 'change', ...(fixture.inspectionId ? { inspection: fixture.inspectionId } : {}) })
  await page.goto(target.href)
  await page.getByLabel('아이디', { exact: true }).fill(fixture.loginId)
  await page.getByLabel('비밀번호', { exact: true }).fill(fixture.password)
  await page.getByRole('button', { name: '로그인', exact: true }).click()
  if (fixture.inspectionId) {
    const request = page.getByRole('button', { name: 'AI 검수 안내 요청' })
    await request.waitFor()
    assert.equal(await request.isEnabled(), false)
    await page.getByRole('checkbox', { name: /AI 검수 안내 이용에 동의/ }).check()
    await request.click()
    await page.getByRole('heading', { name: 'AI 검수 절차 초안' }).waitFor({ timeout: 36_000 })
    await page.getByText('실행 전 · 합격 판정 전', { exact: true }).waitFor()
  } else {
    await page.getByRole('region', { name: '현재 확정 계약 요약' }).waitFor()
    await page.getByRole('button', { name: '새 변경 요청', exact: true }).click()
    await page.getByLabel('요청 내용').fill('손님용 화면에 합의한 메뉴와 가격이 표시되지 않아요. 이 문제를 수정해 주세요.')
    await page.getByRole('button', { name: '변경 요청 등록' }).click()
    const analyze = page.getByRole('button', { name: 'AI 분석 요청' })
    await analyze.waitFor()
    assert.equal(await analyze.isEnabled(), false)
    await page.getByRole('checkbox', { name: /AI 검토에 동의/ }).check()
    await analyze.click()
    if (fixture.expectFailure) {
      await page.getByText(/요청은 등록했으니 상대방과 직접 논의할 수 있어요/).waitFor({ timeout: 36_000 })
    } else {
      await page.getByRole('heading', { name: '약속한 기능을 고쳐야 할 수 있어요' }).waitFor({ timeout: 36_000 })
      await page.getByRole('list', { name: '현행 계약 근거' }).getByText(/메뉴와 가격/).first().waitFor()
    }
  }
  for (const width of [1440, 390]) {
    await page.setViewportSize({ width, height: 900 })
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
  }
  assert.deepEqual(errors, [])
  if (fixture.inspectionId) console.log('TEAM_REVIEW_CHROME_PASS session revision delivery criteria 1440 390')
  else if (fixture.expectFailure) console.log('TEAM_CHANGE_FAILURE_CHROME_PASS')
  else console.log('TEAM_CHANGE_CHROME_PASS session request analysis evidence 1440 390')
} finally {
  if (browser) await browser.close()
  await server.close()
}

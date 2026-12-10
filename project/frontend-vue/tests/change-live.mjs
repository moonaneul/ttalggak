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
  await page.goto(new URL('/team/', origin).href)
  await page.getByLabel('아이디', { exact: true }).fill(fixture.loginId)
  await page.getByLabel('비밀번호', { exact: true }).fill(fixture.password)
  await page.getByRole('button', { name: '로그인', exact: true }).click()
  await page.getByLabel('내 프로젝트').selectOption(fixture.workspaceId)
  await page.getByRole('heading', { name: '현행 계약 v1', exact: true }).waitFor()
  await page.getByLabel('요청 내용').fill('손님용 화면에 합의한 메뉴와 가격이 표시되지 않아요. 이 문제를 수정해 주세요.')
  await page.getByRole('button', { name: '변경 요청 등록' }).click()
  const analyze = page.getByRole('button', { name: 'AI 분석 요청' })
  await analyze.waitFor()
  assert.equal(await analyze.isEnabled(), false)
  await page.getByRole('checkbox', { name: /AI 검토에 동의/ }).check()
  await analyze.click()
  await page.getByRole('heading', { name: '기존 범위 보완 후보' }).waitFor({ timeout: 36_000 })
  await page.getByRole('list', { name: '현행 계약 근거' }).getByText(/메뉴와 가격/).first().waitFor()
  for (const width of [1440, 390]) {
    await page.setViewportSize({ width, height: 900 })
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
  }
  assert.deepEqual(errors, [])
  console.log('TEAM_CHANGE_CHROME_PASS session request analysis evidence 1440 390')
} finally {
  if (browser) await browser.close()
  await server.close()
}

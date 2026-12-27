// Read-only navigation against a running run_contract_demo.py instance.
import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
import { createRequire } from 'node:module'

const { chromium } = createRequire(import.meta.url)(process.env.DL_PLAYWRIGHT || 'playwright')
const port = Number(process.argv[2] ?? 5177)
assert.ok(Number.isInteger(port) && port >= 1024 && port <= 65535)
const base = 'http://127.0.0.1:' + port
const home = base + '/team/#/'
const file = new URL('../../storage/demo-seed/contract-auto-' + port + '/receipt.json', import.meta.url)
const state = JSON.parse(await readFile(file, 'utf8'))
assert.equal(state.baseUrl, base)
assert.ok(state.url?.startsWith(home + 'selected-contract/'))
assert.equal(state.features?.feedback, 'READY')
assert.equal(state.features?.documents, 'READY')
const workspace = key => state.projects[key].workspaceId
const section = (key, name) => 'change?workspace=' + workspace(key) + '&section=' + name
const posting = 'postings/' + state.postings.restaurant
const completed = 'projects/' + workspace('completed')
const routes = {
  shop: ['', 'my-work', 'dashboard', 'mypage', 'my-projects', 'postings', posting,
    posting + '/applications', posting + '/recommendations', 'intake', 'intake?draft=new',
    'developers', 'developers/' + state.accounts.vue.memberId, 'notifications', 'account',
    'invitations/sent', 'requests?box=sent', section('completed', 'settlement'),
    section('completed', 'feedback'), completed + '/history', completed + '/contracts/2',
    section('develop', 'closure')],
  java: ['profile', 'applications', 'requests', 'invitations/received', 'recruitment',
    section('completed', 'feedback'), section('completed', 'delivery'), section('change', 'change')],
  academy: [state.url.slice(home.length), section('correction', 'review'), section('correction', 'contract')],
  studio: [section('review', 'documents'), section('review', 'review')],
  react: [section('payment', 'settlement')],
}
const browser = await chromium.launch({ executablePath: process.env.DL_CHROME, headless: true })
let checked = 0
try {
  for (const [alias, links] of Object.entries(routes)) {
    const page = await browser.newPage({ viewport: { width: alias === 'shop' ? 1380 : 390, height: 900 } })
    page.setDefaultTimeout(15000)
    const errors = []
    page.on('pageerror', error => errors.push(error.name))
    await page.goto(home)
    const cards = page.locator('.public-home .job-open')
    await cards.first().waitFor()
    const guestTitles = await cards.allTextContents()
    assert.equal(guestTitles.length, 6)
    await page.getByRole('link', { name: '로그인', exact: true }).click()
    await page.locator('[autocomplete=username]').waitFor()
    assert.equal(page.url(), home + 'login')
    await page.locator('[autocomplete=username]').fill(state.accounts[alias].loginId)
    await page.locator('[autocomplete=current-password]').fill(state.password)
    await page.locator('form button.primary').click()
    await page.locator('.member-name').waitFor()
    await cards.first().waitFor()
    assert.equal(page.url(), home)
    assert.deepEqual(await cards.allTextContents(), guestTitles)
    page.on('response', response => {
      const { pathname } = new URL(response.url())
      if (pathname.startsWith('/api/') && response.status() >= 400) errors.push([pathname, response.status()])
    })
    for (const hash of links) {
      const label = alias + ' /' + hash
      await page.goto(home + hash)
      // A hash-only navigation can resolve while the previous view is still visible.
      await page.reload({ waitUntil: 'networkidle' })
      const main = page.locator('#team-content')
      await main.locator('h1:visible, h2:visible').first().waitFor()
      assert.equal(page.url(), home + hash, label)
      assert.equal(await page.getByRole('main').count(), 1, label)
      assert.deepEqual(await main.locator('[role=alert]:visible').allInnerTexts(), [], label)
      assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), label)
      if (hash.endsWith('section=feedback')) {
        const text = await main.innerText()
        assert.ok(text.includes('예약 기준을 문서로') && text.includes('업무 범위와 재검수'), label)
      }
      if (hash.startsWith('selected-contract/')) {
        const panel = main.locator('.contract-ai')
        await panel.getByRole('button', { name: '검토 자료 확인' }).click()
        await panel.locator('.facts-grid').waitFor()
        assert.match(await panel.innerText(), /1,120,000원/)
      }
      assert.deepEqual(errors, [], label)
      checked++
    }
    await page.close()
    console.log('PASS', alias, links.length)
  }
  console.log('PASS demo routes', checked)
} finally {
  await browser.close()
}

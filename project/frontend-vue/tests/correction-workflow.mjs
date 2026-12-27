// FR-14-AC01. Mount the real request panel against isolated HTTP fixtures.
import assert from 'node:assert/strict'
import { createRequire } from 'node:module'
import { fileURLToPath } from 'node:url'
import { build } from 'vite'
import vue from '@vitejs/plugin-vue'

const { chromium } = createRequire(import.meta.url)(process.env.DL_PLAYWRIGHT || 'playwright')
const entry = 'virtual:correction-workflow'
const fixture = `
  import { createApp } from 'vue'
  import { createPinia } from 'pinia'
  import { useAuthStore } from '/src/team/auth-store'
  import RevisionPanel from '/src/team/RevisionPanel.vue'
  import '/src/review/review.css'
  import '/src/team/team.css'
  import '/src/team/workflow.css'
  window.renderFixture = async props => {
    const pinia = createPinia()
    await useAuthStore(pinia).bootstrap()
    createApp(RevisionPanel, props).use(pinia).mount('#app')
  }
`
const { output } = await build({
  root: fileURLToPath(new URL('../', import.meta.url)), configFile: false, logLevel: 'error',
  plugins: [vue(), { name: 'fixture', resolveId: id => id === entry ? id : null, load: id => id === entry ? fixture : null }],
  build: { write: false, rollupOptions: { input: entry } },
})
const browser = await chromium.launch({ executablePath: process.env.DL_CHROME, headless: true, args: ['--disable-gpu'] })
try {
  const page = await browser.newPage()
  page.setDefaultTimeout(5000)
  const faults = []
  page.on('pageerror', error => faults.push(error.message))
  const agreement = { revisionId: '1', snapshotHash: 'abc', contract: { items: [], criteria: [], terms: {} } }
  const initial = { workRequestId: '71', workspaceId: '9', kind: 'CORRECTION', baseRevisionId: '1',
    rowVersion: 1, stateEpoch: 2, status: 'WAITING', basisCurrent: true, targetRequirementIds: [],
    description: '모바일에서 취소 버튼이 보이지 않아요.', originInspectionId: null }
  const approved = { ...initial, workRequestId: '72', kind: 'CHANGE', baseRevisionId: '0', status: 'IN_PROGRESS', basisCurrent: false }
  const approvedCorrection = { ...approved, workRequestId: '73', kind: 'CORRECTION' }
  const proposal = { proposalId: '17', status: 'APPROVED',
    contract: { ...agreement.contract, terms: { change: { workRequestId: '73' } } } }
  let row, events, mutations, memberId
  await page.route('**/*', route => {
    const req = route.request()
    const path = new URL(req.url()).pathname
    if (path === '/') return route.fulfill({ contentType: 'text/html', body: '<!doctype html><html lang="ko"><body><main id="app"></main></body></html>' })
    const reply = data => route.fulfill({ json: { data } })
    const pages = items => ({ items, nextCursor: null })
    const data = {
      '/api/v1/auth-capabilities': { jwtAvailable: false },
      '/api/v1/members/me': { memberId, nickname: '참여자', accountType: 'USER', status: 'ACTIVE' },
      '/api/v1/workspaces/9/work-requests': pages([row, approved, approvedCorrection]),
      '/api/v1/workspaces/9/proposals': pages([proposal]),
      '/api/v1/workspaces/9/agreement': agreement,
      '/api/v1/work-requests/71/events': pages(events),
      '/api/v1/work-requests/71/analyses': { workRequestId: row.workRequestId, requestVersion: row.rowVersion, baseRevisionId: row.baseRevisionId, job: null, basisCurrent: row.basisCurrent },
      '/api/v1/ai-change-policy': { version: '1', content: '테스트용 안내' },
      '/api/v1/csrf': { headerName: 'X-CSRF', token: 'test' },
    }
    if (req.method() === 'GET' && Object.hasOwn(data, path)) return reply(data[path])
    if (req.method() === 'POST' && path === '/api/v1/work-requests/71/events') {
      const body = req.postDataJSON()
      mutations.push({ ...body, key: req.headers()['idempotency-key'] })
      events.unshift({ id: String(row.rowVersion), type: body.action, detail: body, createdAt: '2026-12-20T01:00:00Z' })
      const status = { START_WORK: 'IN_PROGRESS', SUBMIT_RESULT: 'AWAITING_CHECK', CONFIRM: 'DONE' }[body.action]
      row = { ...row, rowVersion: row.rowVersion + 1, status, basisCurrent: false }
      return reply(row)
    }
    faults.push(req.method() + ' ' + path)
    return route.abort()
  })
  const mount = async (client, archived = false) => {
    memberId = client ? '7' : '8'
    await page.goto('http://127.0.0.1/')
    for (const asset of output) {
      if (asset.type === 'chunk') await page.addScriptTag({ content: asset.code })
      else if (asset.fileName.endsWith('.css')) await page.addStyleTag({ content: asset.source })
    }
    await page.evaluate(props => window.renderFixture(props), { client, archived, agreement, workspace: '9', phase: 'DEVELOPING' })
    await page.getByRole('group', { name: '변경 요청 선택' }).or(page.getByRole('alert')).first().waitFor()
    assert.deepEqual(faults, [])
    assert.equal(await page.getByRole('group', { name: '변경 요청 선택' }).count(), 1, await page.locator('body').innerText())
    await page.locator('fieldset:not([disabled])').first().waitFor()
  }
  const button = name => page.getByRole('button', { name, exact: true })
  const history = page.getByRole('list', { name: '요청 처리 이력' })
  const start = button('보완 작업 시작')
  const submit = button('보완 결과 등록')
  const confirm = button('확인하고 완료')
  const note = '모바일 360px에서 취소 버튼을 확인했습니다.'
  const fits = async () => assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth), false)
  for (const width of [360, 1280]) {
    await page.setViewportSize({ width, height: 840 })
    row = { ...initial }
    events = []
    mutations = []
    await mount(true)
    assert.equal(await start.count() + await submit.count(), 0)
    await mount(false)
    await start.waitFor()
    await fits()
    assert.ok(await submit.isDisabled())
    await start.click()
    await history.getByText('개발자 보완 작업 시작').waitFor()
    assert.equal(await start.count() + await confirm.count(), 0)
    assert.ok(await submit.isVisible())
    const labels = (await page.locator('.request-choice .badge').allTextContents()).map(name => name.trim())
    assert.deepEqual(labels, ['보완 작업 중', '계약 반영', '계약 반영'])
    await mount(true)
    await page.getByText(/개발자가 보완 작업 중입니다/).waitFor()
    await fits()
    assert.equal(await submit.count() + await confirm.count() + await button('요청 취소').count(), 0)
    await mount(false)
    await page.getByLabel('보완 결과', { exact: true }).fill(note)
    await submit.click()
    await page.getByText(/의뢰인 확인 대기 중입니다/).waitFor()
    assert.equal(await submit.count() + await confirm.count(), 0)
    await mount(true)
    await history.getByText(note).waitFor()
    await fits()
    assert.ok(await button('추가 보완 요청').isDisabled())
    await confirm.click()
    await history.getByText('의뢰인 확인').waitFor()
    const log = await history.innerText()
    await mount(false)
    await history.getByText('의뢰인 확인').waitFor()
    assert.equal(await history.innerText(), log)
    assert.deepEqual(mutations.map(m => [m.action, m.expectedEpoch, m.expectedVersion, m.note]), [
      ['START_WORK', 2, 1, ''], ['SUBMIT_RESULT', 2, 2, note], ['CONFIRM', 2, 3, ''],
    ])
    assert.equal(new Set(mutations.map(m => m.key).filter(Boolean)).size, 3)
    await fits()
    events = []
    row = { ...initial, status: 'DISCUSSING' }
    await mount(false)
    await page.getByLabel('보완 결과', { exact: true }).fill(note)
    assert.ok(await start.isDisabled() && await submit.isEnabled())
    await mount(false, true)
    assert.equal(await start.count() + await submit.count(), 0)
    row = { ...initial, originInspectionId: '6' }
    await mount(false)
    assert.equal(await start.count() + await submit.count(), 0)
    row = { ...initial, status: 'IN_PROGRESS', baseRevisionId: '0', basisCurrent: false }
    await mount(true)
    assert.ok(await button('요청 취소').isVisible())
    await mount(false)
    assert.equal(await start.count() + await submit.count(), 0)
    assert.deepEqual(faults, [])
  }
  console.log('FR-14 correction workflow passed on 360px and 1280px (isolated HTTP fixtures)')
} finally {
  await browser.close()
}

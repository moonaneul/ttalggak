// Exercise the served Vue app with synthetic responses, independent of the live Java test.
import { createRequire } from 'node:module'
import assert from 'node:assert/strict'
import { createServer } from 'vite'
import { mockTeam } from './visual-fixtures.mjs'

const { chromium } = createRequire(import.meta.url)(process.env.DL_PLAYWRIGHT || 'playwright')
const server = await createServer({ server: { host: '127.0.0.1', port: 0, hmr: false } })
await server.listen()
let browser

function inspection(inspectionId, deliveryId, attemptNo) {
  return { workspaceId: '1', inspectionId, deliveryId, attemptNo, revisionId: '12', stateEpoch: 6, rowVersion: 1,
    status: 'OPEN', basisCurrent: true, helpRequestIds: [], correctionRequests: [],
    delivery: { deliveryId, deliveryNo: attemptNo, revisionId: '12', releaseRef: 'r' + attemptNo,
      basisCurrent: true, evidenceEpoch: 1, artifacts: [], checks: [], corrections: [] },
    criteria: ['1', '2'].map(criterionId => ({ criterionId, title: '납품 ' + deliveryId + ' 기준 ' + criterionId,
      method: '검수용 계정으로 목록을 조회합니다.', expectedResult: '목록 ' + criterionId + '이 보입니다.',
      environmentNote: '테스트 환경', evidenceArtifactIds: [], required: true, result: 'UNCHECKED' })),
  }
}
function guide(aiRunId, row) {
  return { aiRunId, status: 'SUCCEEDED', result: {
    execution_status: 'NOT_EXECUTED', overall_acceptance: 'NOT_DECIDED', missing_environment: [],
    guide_items: row.criteria.map(c => ({
      criterion_id: c.criterionId, steps: ['확인 단계 ' + aiRunId], expected_result: c.expectedResult,
      source_ids: ['', '-method', '-environment'].map(s => 'agreement-12-criterion-' + c.criterionId + s)
        .concat(row.deliveryId !== '72' ? [] : c.criterionId === '1'
          ? ['delivery-72-correction-37-observed', 'delivery-72-correction-37-work', 'delivery-72-correction-37-verification']
          : ['delivery-72-correction-37-verification', 'delivery-71-correction-38-verification',
            'delivery-72-correction-991-verification', 'delivery-72-correction-2-verification']),
    })),
  } }
}
try {
  const base = server.resolvedUrls.local[0]
  browser = await chromium.launch({ executablePath: process.env.DL_CHROME, headless: true,
    args: ['--disable-background-networking', '--disable-sync', '--disable-component-update',
      '--disable-breakpad', '--no-first-run', '--metrics-recording-only', '--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1'] })
  const page = await browser.newPage({ viewport: { width: 390, height: 844 }, serviceWorkers: 'block' })
  page.setDefaultTimeout(12000)
  const failures = []
  page.on('pageerror', error => failures.push(error.message))
  await page.route('**/*', route => new URL(route.request().url()).origin === new URL(base).origin
    ? route.continue() : route.abort())
  const { unexpected } = await mockTeam(page)
  const rows = [inspection('81', '71', 1), inspection('82', '72', 2)]
  // IDs intentionally differ from criterion and work request; do not guess from the order.
  rows[1].delivery.corrections = [
    { criterionId: '2', correctionId: '38', workRequestId: '991', verificationText: '다른 항목 확인 결과',
      correctionText: '다른 항목 수정', observedProblem: '다른 항목 문제' },
    { criterionId: '1', correctionId: '37', workRequestId: '990', verificationText: '알림이 한 번만 왔습니다.',
      correctionText: '중복 발송 경로를 제거했습니다.', observedProblem: '알림이 두 번 왔습니다.' },
  ]
  const ids = new Map([['81', '501'], ['82', '502']])
  const keys = []
  const reads = []
  let mode = 'success'
  const delayed = Promise.withResolvers()
  const polling = Promise.withResolvers()
  const deliver = (route, data) => route.fulfill({ json: { data } })
  await page.route('**/api/v1/workspaces/1/inspections*', route => deliver(route, { items: rows, nextCursor: null }))
  await page.route('**/api/v1/inspections/**', async route => {
    const req = route.request()
    const [, id, sub] = new URL(req.url()).pathname.match(/inspections\/(\d+)(\/guides)?$/)
    const row = rows.find(r => r.inspectionId === id)
    if (!sub) return deliver(route, row)
    if (req.method() === 'GET') {
      if (mode === 'old' && id === '81') {
        await delayed.promise
      }
      return deliver(route, { inspectionId: id, deliveryId: row.deliveryId, basisCurrent: true,
        inspectionVersion: mode === 'changed' ? row.rowVersion + 1 : row.rowVersion, evidenceEpoch: mode === 'new-evidence' ? row.delivery.evidenceEpoch + 1 : row.delivery.evidenceEpoch, job: guide(ids.get(id), row) })
    }
    keys.push(req.headers()['idempotency-key'])
    if (mode === 'unavailable' || mode === 'conflict') {
      const stale = mode === 'conflict'
      return route.fulfill({ status: stale ? 409 : 503, json: { error: { code: stale ? 'STALE_REVISION' : 'TEMPORARY_ERROR' } } })
    }
    const run = String(600 + keys.length)
    ids.set(id, run)
    return deliver(route, { aiRunId: run, status: 'PENDING' })
  })
  await page.route('**/api/v1/ai-runs/*', async route => {
    const run = new URL(route.request().url()).pathname.split('/').pop()
    reads.push(run)
    const row = rows.find(r => ids.get(r.inspectionId) === run)
    if (mode === 'poll') await polling.promise
    if (mode === 'stale') return deliver(route, { aiRunId: run, status: 'STALE', result: null })
    const job = guide(run, row)
    if (mode === 'invalid') job.result.guide_items[0].source_ids = ['agreement-11-criterion-1']
    return deliver(route, job)
  })
  await page.goto(new URL('/team/#/change?workspace=1&section=review', base).href)
  const select = page.getByLabel('검수 납품본')
  const consent = page.getByRole('checkbox', { name: /AI 검수 안내 이용/ })
  const submit = page.getByRole('button', { name: /^(검수 방법 받기|다시 요청)$/, exact: true })
  const displayed = id => page.locator('[data-review-run="' + id + '"]')
  const current = async id => {
    if (await page.locator('.guide-card').isHidden()) await page.getByRole('button', {name:'AI 검수 안내',exact:true}).click()
    await displayed(id).getByRole('heading', { name: '항목별 확인 방법' }).waitFor()
    assert.deepEqual(await page.locator('[data-review-run]').evaluateAll(els => els.map(el => el.dataset.reviewRun)), [id])
  }
  const noGuide = async () => {
    await page.getByText(/검수 기준이 바뀌었습니다/).waitFor()
    assert.equal(await page.locator('[data-review-key]').count(), 0)
  }
  await select.selectOption('81')
  await current('501')
  await displayed('501').locator('[data-review-key="501/1"] summary').click()
  await consent.check()
  mode = 'unavailable'
  await submit.click()
  await page.getByText(/이전 검수 안내가 표시됩니다/).waitFor()
  await current('501')
  mode = 'success'
  await submit.click()
  await current('602')
  assert.ok(keys[0])
  assert.equal(keys[1], keys[0], 'Retry an uncertain command with its existing key')
  for (const item of guide('602', rows[0]).result.guide_items) {
    const article = page.locator('[data-review-key="602/' + item.criterion_id + '"]')
    await article.locator('summary').press('Enter')
    await article.locator('small').waitFor()
    assert.equal(await article.locator('small').innerText(), item.source_ids.join(', '))
    const c = rows[0].criteria.find(row => row.criterionId === item.criterion_id)
    assert.deepEqual(await article.locator('[data-review-source]').allTextContents(), [c.expectedResult, c.method, c.environmentNote])
  }
  mode = 'poll'
  const request = page.waitForRequest('**/api/v1/ai-runs/603')
  await submit.click()
  await request
  await displayed('603').getByText(/검수 안내 대기 중|검수 방법 정리 중/).waitFor()
  assert.equal(await displayed('602').count(), 0)
  assert.notEqual(keys[2], keys[1], 'A new command must use a fresh key')
  await select.selectOption('82')
  await current('502')
  const first = page.locator('[data-review-key="502/1"]')
  await first.locator('summary').click()
  const allRefs = await first.locator('[data-review-source]').evaluateAll(nodes =>
    nodes.map(node => [node.dataset.reviewSource, node.innerText]))
  const fix = rows[1].delivery.corrections[1]
  assert.deepEqual(allRefs.slice(3), [
    ['delivery-72-correction-37-observed', fix.observedProblem],
    ['delivery-72-correction-37-work', fix.correctionText],
    ['delivery-72-correction-37-verification', fix.verificationText],
  ])
  assert.equal(await first.getByText(/번호만 표시/).count(), 0)
  const second = page.locator('[data-review-key="502/2"]')
  await second.locator('summary').click()
  await second.getByText(/번호만 표시/).waitFor()
  assert.equal(await second.locator('[data-review-source^="delivery-"]').count(), 0)
  assert.equal(await second.getByText(fix.verificationText).count(), 0)
  const latePoll = page.waitForEvent('requestfinished', r => r.url().endsWith('/ai-runs/603'))
  polling.resolve()
  await latePoll
  await current('502')
  mode = 'old'
  const oldRead = page.waitForRequest('**/api/v1/inspections/81/guides')
  await select.selectOption('81')
  await oldRead
  await select.selectOption('82')
  await current('502')
  const lateHistory = page.waitForEvent('requestfinished', r => r.url().endsWith('/inspections/81/guides'))
  delayed.resolve()
  await lateHistory
  await current('502')
  for (const next of ['stale', 'invalid', 'conflict']) {
    mode = next
    await consent.check()
    await submit.click()
    await noGuide()
    await page.getByRole('button', { name: '최신 검수 정보 불러오기' }).click()
    await current(ids.get('82'))
  }
  // The run is valid, but newer evidence arrives between polling and reading history.
  mode = 'new-evidence'
  await consent.check()
  await submit.click()
  await noGuide()
  assert.equal(await submit.count(), 0)
  mode = 'changed'
  await select.selectOption('81')
  await noGuide()
  assert.equal(await submit.count(), 0)
  assert.deepEqual(reads, ['602', '603', '604', '605', '607'])
  assert.deepEqual(failures, [])
  assert.deepEqual(unexpected, [])
  console.log('REVIEW_REPLACEMENT_PASS synthetic HTTP, retry, new submission, evidence, delivery switch, delayed poll/history, stale, mismatch, 409')
} finally {
  if (browser) await browser.close()
  await server.close()
}

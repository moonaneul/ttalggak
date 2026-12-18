import assert from 'node:assert/strict'
import { captureRelease } from './release-capture.mjs'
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
  let reviewInspection, reviewResponse, reviewReady, previousRun
  let reviewRunId
  let guideRegion
  const timeOrigin = Date.now()
  const mark = () => Date.now() - timeOrigin
  page.on('pageerror', error => errors.push(error.message))
  await page.goto(new URL('/team/#/login', origin).href)
  await page.getByLabel('아이디', { exact: true }).fill(fixture.loginId)
  await page.getByLabel('비밀번호', { exact: true }).fill(fixture.password)
  await page.getByRole('button', { name: '로그인', exact: true }).click()
  await page.getByRole('link', { name: '계약·검수', exact: true }).click()
  await page.getByLabel('내 프로젝트').selectOption(fixture.workspaceId)
  if (fixture.inspectionId) {
    const inspectionPath = '/api/v1/inspections/' + fixture.inspectionId
    const [inspection, history] = await Promise.all([
      ...[inspectionPath, inspectionPath + '/guides'].map(path => page.waitForResponse(
        res => res.request().method() === 'GET' && new URL(res.url()).pathname === path)),
      page.getByLabel('검수 납품본').selectOption(fixture.inspectionId),
    ])
    reviewInspection = (await inspection.json()).data
    const latest = (await history.json()).data
    assert.equal(latest.inspectionId, reviewInspection.inspectionId)
    assert.equal(latest.deliveryId, reviewInspection.deliveryId)
    assert.equal(latest.inspectionVersion, reviewInspection.rowVersion)
    assert.equal(latest.evidenceEpoch, reviewInspection.delivery.evidenceEpoch)
    assert.ok(latest.basisCurrent)
    assert.equal(latest.job.status, 'SUCCEEDED')
    previousRun = latest.job.aiRunId
    const oldKey = previousRun + '/' + reviewInspection.criteria[0].criterionId
    const previous = page.locator('[data-review-key="' + oldKey + '"] details')
    await previous.locator('summary').click()
    await previous.locator('small').waitFor({ state: 'visible' })
    const request = page.getByRole('button', { name: 'AI 검수 안내 요청' })
    await request.waitFor()
    assert.equal(await request.isEnabled(), false)
    await page.getByRole('checkbox', { name: /AI 검수 안내 이용에 동의/ }).check()
    // A previous run for this inspection may already be on screen when we submit.
    const [created, completed] = await Promise.all([
      page.waitForResponse(res => res.request().method() === 'POST' &&
        new URL(res.url()).pathname.endsWith('/inspections/' + fixture.inspectionId + '/guides')),
      page.waitForResponse(async res => {
        if (!new URL(res.url()).pathname.startsWith('/api/v1/ai-runs/') || res.request().method() !== 'GET') return false
        const task = (await res.json().catch(() => null))?.data
        return Boolean(task?.result?.guide_items && task.status === 'SUCCEEDED' && task.aiRunId !== previousRun)
      }, { timeout: 36_000 }),
      request.click(),
    ])
    assert.ok(created.ok(), 'Review request failed ' + created.status())
    reviewRunId = String((await created.json()).data.aiRunId)
    assert.match(reviewRunId, /^\d+$/)
    assert.notEqual(reviewRunId, previousRun)
    assert.equal(new URL(completed.url()).pathname, '/api/v1/ai-runs/' + reviewRunId)
    reviewResponse = (await completed.json()).data
    reviewReady = mark()
    assert.equal(reviewResponse.aiRunId, reviewRunId)
    assert.equal(reviewResponse.result.execution_status, 'NOT_EXECUTED')
    assert.equal(reviewResponse.result.overall_acceptance, 'NOT_DECIDED')
    guideRegion = page.locator('[data-review-run="' + reviewRunId + '"]')
    await guideRegion.getByRole('heading', { name: 'AI 검수 절차 초안' }).waitFor({ timeout: 36_000 })
    await guideRegion.getByText('실행 전 · 합격 판정 전', { exact: true }).waitFor()
    assert.equal(await previous.count(), 0)
    assert.equal(await page.locator('[data-review-run]').count(), 1)
    assert.equal(await guideRegion.locator('[data-review-key]').count(), reviewInspection.criteria.length)
    assert.equal(reviewResponse.result.guide_items.length, reviewInspection.criteria.length)
  } else {
    await page.getByRole('heading', { name: '현행 계약 v1', exact: true }).waitFor()
    // The agreed display defect can be resolved by a deterministic contract rule.
    // Use a scope change that requires the model to test provider interruption.
    const description = fixture.expectFailure
      ? '예약 전날 손님에게 자동 알림을 보내 주세요.'
      : '손님용 화면에 합의한 메뉴와 가격이 표시되지 않아요. 이 문제를 수정해 주세요.'
    await page.getByLabel('요청 내용').fill(description)
    await page.getByRole('button', { name: '변경 요청 등록' }).click()
    const analyze = page.getByRole('button', { name: 'AI 분석 요청' })
    await analyze.waitFor()
    assert.equal(await analyze.isEnabled(), false)
    await page.getByRole('checkbox', { name: /AI 검토에 동의/ }).check()
    await analyze.click()
    if (fixture.expectFailure) {
      await page.getByText(/요청은 등록되어 있으며 수동으로 협의할 수 있습니다/).waitFor({ timeout: 36_000 })
    } else {
      const resultName = fixture.expectPrerequisite ? '추가 확인 필요' : '기존 범위 보완 후보'
      await page.getByRole('heading', { name: resultName }).waitFor({ timeout: 36_000 })
      await page.getByRole('list', { name: '현행 계약 근거' }).getByText(/메뉴와 가격/).first().waitFor()
      if (fixture.expectPrerequisite) console.log('CHANGE_FINAL_VARIANT_VUE NEEDS_CLARIFICATION')
    }
  }
  if (!fixture.expectFailure) {
    for (const criterion of reviewInspection?.criteria ?? [null]) {
      const key = criterion ? reviewRunId + '/' + criterion.criterionId : null
      const source = criterion ? guideRegion.locator('[data-review-key="' + key + '"] details')
        : page.getByRole('list', { name: '현행 계약 근거' }).locator('details').first()
      const summary = source.getByText('근거 번호 확인', { exact: true })
      await summary.waitFor()
      assert.equal(await source.locator('small').isVisible(), false)
      const rendered = mark()
      const opened = mark()
      await summary.click()
      const value = source.locator('small')
      await value.waitFor({ state: 'visible' })
      const initial = await value.innerText()
      await page.waitForFunction(el => el.isConnected && el.closest('details')?.open &&
        el.getClientRects().length > 0 && /agreement-/.test(el.innerText), await value.elementHandle())
      const observed = await value.innerText()
      assert.equal(await value.isVisible(), true)
      assert.match(observed, /agreement-/)
      if (criterion) {
        const item = reviewResponse.result.guide_items.find(row => row.criterion_id === criterion.criterionId)
        assert.ok(item, 'Missing API evidence for rendered review criterion ' + key)
        const ids = item.source_ids
        assert.equal(observed.trim(), ids.join(', '))
        const sourceId = 'agreement-' + reviewInspection.revisionId + '-criterion-' + criterion.criterionId
        for (const [suffix, text] of [['', criterion.expectedResult], ['-method', criterion.method],
          ['-environment', criterion.environmentNote]]) {
          assert.ok(ids.includes(sourceId + suffix))
          if (!text) continue
          const quote = source.locator('[data-review-source="' + sourceId + suffix + '"]')
          assert.equal(await quote.isVisible(), true)
          assert.equal(await quote.textContent(), text)
        }
        const sample = JSON.stringify({key, previousRun, api:reviewReady, ids, rendered, opened, initial,
          observed, read:mark(), sourceMatched:true})
        console.log('REVIEW_TIMING ' + sample)
        if (process.env.DLK_REVIEW_TRACE) require('node:fs').appendFileSync(process.env.DLK_REVIEW_TRACE, sample + '\n')
      }
      await summary.click()
    }
  }
  for (const width of [1440, 390]) {
    await page.setViewportSize({ width, height: 900 })
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
    if (fixture.inspectionId) {
      const guideHeading = guideRegion.getByRole('heading', { name: 'AI 검수 절차 초안' })
      await guideHeading.waitFor()
      await captureRelease(page, '07-review-guide-' + width, guideHeading)
    } else if (fixture.expectFailure) {
      await captureRelease(page, '11-change-manual-' + width, page.getByText(/요청은 등록되어 있으며 수동으로 협의할 수 있습니다/))
    } else {
      const resultName = fixture.expectPrerequisite ? '추가 확인 필요' : '기존 범위 보완 후보'
      await captureRelease(page, '06-change-evidence-' + width, page.getByRole('heading', { name: resultName }))
    }
  }
  if (fixture.expectPrerequisite) {
    await page.getByRole('link', { name: '의뢰와 초대', exact: true }).click()
    await page.getByRole('button', { name: / 열기$/ }).first().waitFor()
    await page.evaluate(() => document.fonts.ready)
    const layout = await page.evaluate(() => ({
      viewport: innerWidth,
      content: document.documentElement.scrollWidth,
    }))
    assert.equal(layout.viewport, 390)
    assert.equal(layout.content, layout.viewport, 'Saved draft titles must fit the mobile viewport')
    await captureRelease(page, '14-intake-drafts-390', page.getByRole('heading', { name: '의뢰 초안' }))
    console.log('TEAM_INTAKE_DRAFT_WIDTH_PASS ' + JSON.stringify(layout))
  }
  assert.deepEqual(errors, [])
  if (fixture.inspectionId) console.log('TEAM_REVIEW_CHROME_PASS session revision delivery criteria 1440 390')
  else if (fixture.expectFailure) console.log('TEAM_CHANGE_FAILURE_CHROME_PASS')
  else console.log('TEAM_CHANGE_CHROME_PASS session request analysis evidence 1440 390')
} finally {
  if (browser) await browser.close()
  await server.close()
}

import assert from 'node:assert/strict'
import { createRequire } from 'node:module'
import { createServer as createPortProbe } from 'node:net'
import { createServer } from 'vite'

// Synthetic API fixture: exercise the actual Vue routes without touching the development DB.
const require = createRequire(import.meta.url)
const { chromium } = require(process.env.DL_PLAYWRIGHT || 'playwright')
const probe = createPortProbe()
await new Promise(resolve => probe.listen(0, '127.0.0.1', resolve))
const port = probe.address().port
await new Promise(resolve => probe.close(resolve))
const server = await createServer({ server: { host: '127.0.0.1', port, strictPort: true } })
await server.listen()
const origin = server.resolvedUrls.local[0]
const base = '/api/v1'
const workspace = '40'
const client = '10', developer = '11'
const original = {
  workspaceId: workspace, revisionId: '21', versionNo: 1, snapshotHash: 'confirmed-v1', confirmedAt: '2026-12-11T03:00:00Z', decisions: [],
  contract: { amountWon: 1000000, durationDays: 10, parties: { clientId: client, developerId: developer }, terms: { supplement: {} },
    scheduleAndReview: { reviewDays: 2 }, payments: [{ sequenceNo: 1, amount: 1000000, dueDate: null, conditionText: '검수 합격 후 지급' }], criteria: [],
    items: [
      { requirementId: '31', title: '관리자 공지', description: '운영자가 공지를 등록합니다.', kind: 'FUNCTION', scopeType: 'INCLUDED' },
      { requirementId: '32', title: '문자 알림', description: '예약자에게 문자로 알려줍니다.', kind: 'FUNCTION', scopeType: 'INCLUDED' },
    ] },
}
const current = structuredClone(original)
Object.assign(current, { revisionId: '22', versionNo: 2, snapshotHash: 'confirmed-v2' })
Object.assign(current.contract, { amountWon: 1200000, durationDays: 12 })
current.contract.payments[0].amount = 1200000
const proposed = structuredClone(current)
Object.assign(proposed, { revisionId: '23', proposalId: '71', snapshotHash: 'proposed-v3', status: 'PENDING', proposerId: developer, responderId: client,
  basisCurrent: true, candidateRowVersion: 1, stateEpoch: 12, expiresAt: '2027-01-01T00:00:00Z', canAccept: true })
delete proposed.versionNo
delete proposed.confirmedAt
Object.assign(proposed.contract, { amountWon: 1500000, durationDays: 15 })
proposed.contract.payments[0].amount = 1500000
proposed.contract.terms.change = { workRequestId: '51', baseRevisionId: '22', baseSnapshotHash: 'confirmed-v2', classificationReason: '온라인 예약 기능 추가 및 문자 발송 제외', amountDeltaWon: 300000, durationDeltaDays: 3, baseAmountWon: 1200000, baseDurationDays: 12, requestKind: 'CHANGE', requestVersion: 1 }
proposed.contract.items[0].description = '운영자가 공지를 등록하고 수정합니다.'
proposed.contract.items[1].scopeType = 'EXCLUDED'
proposed.contract.items.push({ requirementId: '33', title: '온라인 예약', description: '고객이 날짜와 시간을 선택해 예약합니다.', kind: 'FUNCTION', scopeType: 'INCLUDED' })
const request = { workRequestId: '51', description: '온라인 예약을 추가하고 관리자 공지를 수정해 주세요.', kind: 'CHANGE', status: 'DISCUSSING', basisCurrent: true, baseRevisionId: '22', rowVersion: 1, stateEpoch: 12, targetRequirementIds: ['31'], desiredBy: null }
const second = { ...request, workRequestId: '52', description: '공지 수정 조건을 확인해 주세요.', kind: 'UNKNOWN', status: 'WAITING' }
const result = { aiRunId: '81', status: 'SUCCEEDED', error: null, result: {
  classification_candidate: 'CONTRACT_CHANGE_CANDIDATE', explanation: '현재 계약에는 공지 등록만 포함되어 있어 예약 기능과 공지 수정의 추가 범위를 협의해야 합니다.',
  questions: ['예약 취소 마감은 언제인가요?'], source_ids: ['agreement-22-requirement-31'],
} }
let browser
try {
  browser = await chromium.launch({ executablePath: process.env.DL_CHROME, headless: true })
  for (const role of ['CLIENT', 'DEVELOPER']) {
    const page = await browser.newPage({ viewport: { width: 1440, height: 900 } })
    const member = role === 'CLIENT' ? client : developer
    let confirmed = current, proposalStatus = 'PENDING', activeSecondJob = false, starts = 0, accepted = 0
    const errors = [], unknown = [], startKeys = []
    page.on('pageerror', error => errors.push(error.message))
    await page.route('**/api/v1/**', async route => {
      const req = route.request(), url = new URL(req.url()), path = url.pathname.slice(base.length)
      const send = data => route.fulfill({ json: { data } })
      const rows = [request, second].map(row => ({ ...row, ...(confirmed.versionNo === 3 ? { basisCurrent: false, status: row === request ? 'IN_PROGRESS' : row.status } : {}) }))
      if (path === '/notifications' && req.method() === 'GET') return send({ items: [], nextCursor: null, unreadCount: 0 })
      if (path === '/auth-capabilities') return send({ jwtAvailable: false })
      if (path === '/members/me') return send({ memberId: member, loginId: 'qa_contract_ui', nickname: role === 'CLIENT' ? '합성 의뢰인' : '합성 개발자', accountType: 'USER', status: 'ACTIVE' })
      if (path === '/registration-policy') return send({ status: 'DRAFT' })
      if (path === '/csrf') return send({ token: 'fixture', headerName: 'X-CSRF-TOKEN' })
      if (path === '/members/me/workspaces') return send({ items: [{ workspaceId: workspace, title: '합성 예약 사이트', mySide: role, phase: 'DEVELOPING', currentRevisionId: confirmed.revisionId, archived: false, nextAction: null }], nextCursor: null })
      if (path === `/workspaces/${workspace}`) return send({ phase: 'DEVELOPING', currentRevisionId: confirmed.revisionId, stateEpoch: 12, currentDeliveryId: null })
      if (path === `/workspaces/${workspace}/agreement`) {
        const version = Number(url.searchParams.get('versionNo'))
        return send(version === 1 ? original : version === 2 ? current : confirmed)
      }
      if (path === `/workspaces/${workspace}/versions`) return send({ workspaceId: workspace, currentRevisionId: confirmed.revisionId,
        items: [confirmed, ...(confirmed.versionNo === 3 ? [current] : []), original].map(row => ({ revisionId: row.revisionId, versionNo: row.versionNo, snapshotHash: row.snapshotHash, confirmedAt: row.confirmedAt, amountWon: row.contract.amountWon, durationDays: row.contract.durationDays })), nextCursor: null })
      if (path === `/workspaces/${workspace}/work-requests`) return send({ items: rows, nextCursor: null })
      if (path === `/workspaces/${workspace}/proposals`) return send({ items: [{ ...proposed, status: proposalStatus, basisCurrent: proposalStatus === 'PENDING', canAccept: proposalStatus === 'PENDING' && role === 'CLIENT' }], nextCursor: null })
      if (path === '/ai-change-policy') return send({ version: 'fixture-v1', content: '합성 분석 이용 안내' })
      if (/^\/work-requests\/5[12]\/events$/.test(path)) return send({ items: [], nextCursor: null })
      if (/^\/work-requests\/5[12]\/analyses$/.test(path)) {
        const row = rows.find(r => path.includes('/' + r.workRequestId + '/'))
        if (req.method() === 'POST') {
          assert.equal(role, 'CLIENT'); assert.equal(row.workRequestId, '52'); assert.equal(req.postDataJSON().allowAiUse, true)
          assert.equal(req.postDataJSON().expectedVersion, row.rowVersion)
          startKeys.push(req.headers()['idempotency-key']); starts++; activeSecondJob = true
          return send({ aiRunId: String(81 + starts), status: 'PENDING', result: null, error: null })
        }
        return send({ workRequestId: row.workRequestId, requestVersion: row.rowVersion, baseRevisionId: row.baseRevisionId, basisCurrent: row.basisCurrent,
          job: row.workRequestId === '51' ? result : activeSecondJob ? { ...result, aiRunId: String(81 + starts) } : null })
      }
      if (/^\/ai-runs\/(82|83)$/.test(path)) return send({ ...result, aiRunId: path.split('/').pop() })
      if (path === '/proposals/71/accept') {
        assert.equal(role, 'CLIENT'); assert.equal(req.method(), 'POST'); accepted++
        confirmed = { ...proposed, versionNo: 3, confirmedAt: '2026-12-18T03:00:00Z', decisions: [] }
        proposalStatus = 'APPROVED'; return send(confirmed)
      }
      unknown.push(path); return route.fulfill({ status: 404, json: { error: { code: 'RESOURCE_NOT_FOUND' } } })
    })
    await page.goto(new URL('/team/#/projects?workspace=40&section=change', origin).href)
    const overview = page.getByRole('region', { name: '현재 확정 계약 요약' })
    await overview.getByText('1,200,000원', { exact: true }).waitFor()
    await overview.getByText('1,000,000원', { exact: true }).waitFor()
    await overview.getByText('+200,000원', { exact: true }).waitFor()
    await overview.getByText('양측 동의 시 적용 금액', { exact: false }).first().waitFor()
    const note = page.getByRole('button', { name:'현재 단계 도움말' })
    await note.focus()
    await page.getByRole('button', { name: /온라인 예약을 추가하고 관리자 공지를 수정해 주세요/ }).click()
    const comparison = page.locator('dl[aria-label="계약 금액과 기간 비교"]')
    await comparison.locator('dd.changed').filter({hasText: /변동\+300,000원$/}).waitFor()
    await comparison.locator('dd').filter({hasText: /양측 동의 시 적용1,500,000원$/}).waitFor()
    await page.getByText('추가 1건', { exact: true }).waitFor()
    await page.getByText('변경 1건', { exact: true }).waitFor()
    await page.getByText('제외 1건', { exact: true }).waitFor()
    const feedback = page.getByRole('region', { name: 'AI 변경 검토' })
    await feedback.getByRole('heading', { name: '계약을 변경해야 할 수 있어요' }).waitFor()
    await feedback.getByRole('heading',{ name:/요청별 계약 확인/ }).waitFor()
    await feedback.getByText('예약 취소 마감은 언제인가요?').waitFor()
    await feedback.getByText('운영자가 공지를 등록합니다.', { exact: true }).waitFor()
    const accept = page.getByRole('button', { name: '동의하고 개정 계약 확정' })
    if (role === 'CLIENT') {
      assert.equal(await accept.isEnabled(), false)
      await note.focus()
      await page.getByRole('tooltip').filter({ hasText:'변경 조건을 확인하고 응답해 주세요.' }).waitFor()
    } else {
      await note.focus()
      assert.equal(await accept.count(), 0)
      await page.getByText('상대방의 응답을 기다리고 있어요.', { exact: false }).waitFor()
    }
    await note.press('Escape')
    for (const width of [1440, 390]) {
      await page.setViewportSize({ width, height: 900 })
      assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), `${role} ${width}px overflow`)
    }
    await page.setViewportSize({ width: 1440, height: 900 })
    if (process.env.DL_UI_SCREENSHOTS) await page.screenshot({ path: `${process.env.DL_UI_SCREENSHOTS}/${role.toLowerCase()}-change.png`, fullPage: true })
    await page.getByRole('button', { name: /공지 수정 조건을 확인해 주세요/ }).click()
    if (role === 'CLIENT') {
      const analyze = feedback.getByRole('button', { name: 'AI 분석 요청' })
      await analyze.waitFor(); assert.equal(await analyze.isEnabled(), false)
      await feedback.getByRole('checkbox', { name: /AI 검토에 동의/ }).check(); await analyze.click()
      await feedback.getByRole('heading', { name: '계약을 변경해야 할 수 있어요' }).waitFor()
      assert.equal(starts, 1)
      const repeat = feedback.getByRole('button', { name: '다시 분석 요청', exact: true })
      assert.equal(await repeat.isEnabled(), false)
      await feedback.getByRole('checkbox', { name: /AI 검토에 동의/ }).check()
      const repeated = page.waitForResponse(response => response.request().method() === 'POST' && new URL(response.url()).pathname === '/api/v1/work-requests/52/analyses')
      await repeat.click()
      await repeated
      await feedback.getByRole('heading', { name: '계약을 변경해야 할 수 있어요' }).waitFor()
      assert.equal(starts, 2)
      assert.ok(startKeys.every(Boolean))
      assert.notEqual(startKeys[0], startKeys[1])
      assert.equal(await repeat.isEnabled(), false)
      await page.getByRole('button', { name: /온라인 예약을 추가하고 관리자 공지를 수정해 주세요/ }).click()
      await page.getByRole('checkbox', { name: /변경 조건과 개정안 전체를 확인/ }).check()
      await accept.click()
      await overview.getByText('3차 계약', { exact: true }).waitFor()
      await overview.getByText('1,500,000원', { exact: true }).waitFor()
      await overview.getByText('+500,000원', { exact: true }).waitFor()
      assert.equal(accepted, 1)
      await page.getByRole('button', { name: '계약', exact: true }).click()
      await page.getByText('+300,000원 · +3일', { exact: true }).waitFor()
      if (process.env.DL_UI_SCREENSHOTS) await page.screenshot({ path: `${process.env.DL_UI_SCREENSHOTS}/confirmed-contract.png`, fullPage: true })
    } else {
      await feedback.getByText(/검토 요청 전/).waitFor()
      assert.equal(await feedback.getByRole('button', { name: 'AI 분석 요청' }).count(), 0)
      assert.equal(starts, 0)
    }
    assert.deepEqual(unknown, [])
    assert.deepEqual(errors, [])
    console.log(`${role}: contract summary, change comparison, AI result access, 390px layout PASS`)
    await page.close()
  }
} finally {
  if (browser) await browser.close()
  await server.close()
}

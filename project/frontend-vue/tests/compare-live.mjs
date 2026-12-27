import { setupProfile } from './profile-setup.mjs'
import assert from 'node:assert/strict'
import { captureRelease } from './release-capture.mjs'
import { randomUUID } from 'node:crypto'
import { createRequire } from 'node:module'
import { createServer } from 'vite'
import { finishProject, waitForAnalysis } from './chain-workflow.mjs'
import { verifyDocuments, verifyFeedback, verifyHistory } from './workspace-workflow.mjs'

const { chromium } = createRequire(import.meta.url)(process.env.DL_PLAYWRIGHT || 'playwright')
const java = new URL(process.argv[2])
const relay = new URL(process.env.TEST_MODEL_RELAY_URL)
for (const url of [java, relay]) assert.equal(url.hostname, '127.0.0.1')
const server = await createServer({
  server: { host: '127.0.0.1', port: 0, hmr: false, proxy: { '/api': { target: java.origin } } },
})
await server.listen()
const home = server.resolvedUrls.local[0]
let browser

async function request(page, path, method = 'GET', data) {
  const headers = {}
  if (method !== 'GET') {
    const { headerName, token } = await api(page, '/csrf')
    headers[headerName] = token
    headers['Idempotency-Key'] = randomUUID()
  }
  return page.request.fetch(new URL('/api/v1' + path, home).href, { method, data, headers })
}
async function api(page, path, method = 'GET', data) {
  const result = await request(page, path, method, data)
  assert.ok(result.ok(), method + ' ' + path + ' HTTP ' + result.status() + ' ' + await result.text())
  return (await result.json()).data
}
async function account(nickname, profile = false, matchingOptIn = false) {
  const page = await browser.newPage({ viewport: { width: 390, height: 844 } })
  page.setDefaultTimeout(18000)
  const loginId = 'cmp_' + randomUUID().replaceAll('-', '').slice(0, 10)
  const password = 'Synthetic-compare-Chrome!'
  const policy = await api(page, '/registration-policy')
  const user = await api(page, '/members', 'POST', { loginId, password, nickname, termsVersion: policy.terms.version, privacyVersion: policy.privacy.version })
  await api(page, '/sessions', 'POST', { loginId, password })
  if (profile) {
    await setupProfile((method, path, body) => api(page, path, method, body), {
      headline: nickname + ' 웹 개발', bio: '합성 개발자', isPublic: true, matchingOptIn,
      title: '온라인 예약 접수와 취소',
      summary: '고객이 웹에서 예약을 신청할 수 있는 화면을 구현하고 예약을 취소할 수 있는 기능을 개발했습니다.',
    })
  }
  return { page, id: user.memberId, loginId, nickname }
}
async function publish(page) {
  const items = [
    ['예약 등록', '고객이 웹에서 예약을 신청할 수 있어야 합니다.'],
    ['예약 취소', '방문 2시간 전까지 고객이 웹에서 예약을 취소할 수 있습니다.'],
    ['문자 안내', '예약 승인 결과를 문자로 전송합니다.'],
    ['예약 목록', '관리자가 예약 목록을 조회합니다.'],
    ['CSV 다운로드', '관리자가 예약 목록을 CSV로 내려받습니다.'],
  ].map(([title, text]) => ({ itemId: null, itemKey: null, title, text, kind: 'FEATURE', audience: 'COMMON', state: 'KNOWN' }))
  const title = '레스토랑 예약 비교'
  const budget = { budgetMode: 'AMOUNT', budgetAmountWon: 3000000, deadlineMode: 'NEGOTIABLE', desiredCompletionDate: null }
  const brief = '동네 식당 웹에 메뉴 소개와 고객 온라인 예약 접수를 넣어 주세요. 고객이 방문 몇 시간 전까지 취소할 수 있는지는 아직 미정입니다. 자동 알림은 이번 계약에서 제외합니다.'
  const draft = await api(page, '/drafts', 'POST', { title, brief, ...budget, items: [
    { itemId: null, itemKey: null, title: '영업시간 표시', text: '매장의 영업시간을 공개합니다.', kind: 'FEATURE', audience: 'COMMON', state: 'KNOWN' },
    { itemId: null, itemKey: null, title: '자동 알림', text: '이번 계약에 포함하지 않습니다.', kind: 'FEATURE', audience: 'COMMON', state: 'EXCLUDED' },
  ] })
  const consent = await api(page, '/ai-consultation-policy')
  const consultation = await api(page, `/drafts/${draft.draftId}/consultations`, 'POST', {
    expectedVersion: draft.rowVersion, allowAiUse: true, consentVersion: consent.version,
  })
  await waitForAnalysis(api, page, consultation.aiRunId)
  const manual = await api(page, `/drafts/${draft.draftId}`, 'PATCH', { title, ...budget, expectedVersion: draft.rowVersion,
    brief: '합의한 예약 등록, 예약 취소, 문자 안내, 관리자 목록과 CSV 다운로드.', items })
  const posting = await api(page, '/postings', 'POST', { draftId: manual.draftId, expectedDraftVersion: manual.rowVersion,
    recruitDeadline: new Date(Date.now() + 72 * 3600000).toISOString(), confirmPublicContent: true })
  return { posting, consultation: consultation.aiRunId, draftId: draft.draftId }
}
const records = [
  ['INCLUDED', '고객이 웹에서 예약 신청을 할 수 있는 화면을 구현합니다.'],
  ['INCLUDED', '손님이 방문 3시간 전까지 웹에서 취소할 수 있게 구현합니다.'],
  ['EXCLUDED', '예약 승인 결과 문자 발송은 제공하지 않습니다.'],
  ['INCLUDED', '추가 비용이 확정되면 관리자가 예약 목록을 조회할 수 있게 합니다.'],
]
const proof = app => ({ expectedApplicationVersion: app.rowVersion,
  baseApplicationRevisionId: app.applicationRevisionId })

async function apply(page, posting, role, invitationId = null) {
  const answers = role === 'A' ? posting.items.map(i => ({ itemId: i.itemId, state: 'INCLUDED', text: i.text }))
    : records.map(([state, text], i) => ({ itemId: posting.items[i].itemId, state, text }))
  const input = { postingRevisionId: posting.postingRevisionId, quoteAmountWon: role === 'A' ? 3000000 : 3300000,
    durationDays: role === 'A' ? 21 : 24, availableStartDate: null, answers,
    ...(invitationId ? { invitationId } : {}),
    workPlan: `${role}안 일정과 화면 설계`, additionalCosts: '합의 범위 외 작업은 개별 협의' }
  return { input, row: await api(page, '/postings/' + posting.postingId + '/applications', 'POST', input) }
}
async function begin(page, section, app, applicant, again = false) {
  assert.equal(app.applicantId, applicant.id)
  const cell = section.getByRole('columnheader').filter({ hasText: applicant.nickname })
  const action = cell.getByRole('button', { name: again ? '다시 분석' : '제안 분석 요청', exact: true })
  const consent = section.getByRole('checkbox', { name: '선택한 제안의 분석 요청에 동의합니다.' })
  assert.equal(await consent.isChecked(), false)
  await consent.check()
  const submitted = page.waitForResponse(r => r.request().method() === 'POST' && new URL(r.url()).pathname === '/api/v1/applications/' + app.applicationId + '/analyses')
  await action.click()
  const response = await submitted
  assert.equal(response.status(), 202, await response.text())
  const job = (await response.json()).data
  let result
  const until = Date.now() + 45000
  do {
    result = await api(page, '/ai-runs/' + job.aiRunId)
    if (['SUCCEEDED', 'FAILED', 'STALE'].includes(result.status)) break
    await new Promise(resolve => setTimeout(resolve, 400))
  } while (Date.now() < until)
  assert.ok(['SUCCEEDED', 'FAILED', 'STALE'].includes(result.status), 'New analysis did not become terminal')
  if (result.error) {
    assert.equal(result.status, 'FAILED')
    const failure = cell.getByRole('status').filter({ hasText: '분석 실패' })
    await failure.waitFor()
    assert.match(await failure.innerText(), /지원서 원문.*다시 분석/)
    assert.equal(await cell.getByRole('button', { name: '다시 분석', exact: true }).isVisible(), true)
  } else {
    assert.equal(result.status, 'SUCCEEDED')
    await cell.getByText('분석 완료', { exact: true }).waitFor()
  }
  return { run: job.aiRunId, result }
}
async function arm(mode) {
  const response = await fetch(new URL(mode === 'restart' ? '/restart' : '/arm/' + mode, relay), {
    method: 'POST', headers: { Authorization: 'Bearer ' + process.env.TEST_MODEL_RELAY_TOKEN },
  })
  assert.ok(response.ok)
}
function futureLocal() {
  const date = new Date(Date.now() + 86_400_000)
  return new Date(date - date.getTimezoneOffset() * 60000).toISOString().slice(0, 16)
}

try {
  browser = await chromium.launch({ executablePath: process.env.DL_CHROME, headless: true })
  const owner = await account('비교 의뢰인')
  const devA = await account('예약 A안', true, true)
  const devB = await account('예약 B안', true)
  const outsider = await account('미제출 개발자', true)
  const page = owner.page
  const errors = []
  for (const member of [owner, devA, devB]) member.page.on('pageerror', e => errors.push(e.message))
  const { posting, consultation, draftId } = await publish(page)
  const recommendationPolicy = await api(page, '/ai-recommendation-policy')
  const recommendation = await api(page, `/postings/${posting.postingId}/recommendations`, 'POST', {
    expectedVersion: posting.rowVersion, allowAiUse: true, consentVersion: recommendationPolicy.version,
  })
  const match = await waitForAnalysis(api, page, recommendation.aiRunId)
  assert.ok(match.result.candidates.some(row => row.member_id === devA.id))
  const invite = await api(page, `/postings/${posting.postingId}/support-invitations`, 'POST', {
    postingRevisionId: posting.postingRevisionId, recipientId: devA.id, aiRunId: recommendation.aiRunId, message: '공개 지원 요청',
  })
  const [a, b] = await Promise.all([apply(devA.page, posting, 'A', invite.invitationId), apply(devB.page, posting, 'B')])
  assert.equal(a.row.route, 'AI_RECOMMENDATION_INVITE')
  assert.equal((await request(outsider.page, '/applications/' + a.row.applicationId + '/analyses')).status(), 404)
  assert.equal((await request(devA.page, '/applications/' + a.row.applicationId + '/analyses')).status(), 404)
  await page.goto(new URL('/team/#/postings/' + posting.postingId + '/applications', home).href)
  await page.getByRole('button', { name: '제출 제안 비교 열기' }).click()
  const section = page.getByRole('region', { name: '제출 제안 비교' })
  await section.getByRole('checkbox', { name: '선택한 제안의 분석 요청에 동의합니다.' }).waitFor()
  assert.equal(await section.getByRole('checkbox', { name: outsider.nickname + ' 제안' }).count(), 0)
  const second = await begin(page, section, b.row, devB)
  const first = await begin(page, section, a.row, devA)
  for (const result of [first.result, second.result]) assert.equal(result.status, 'SUCCEEDED', JSON.stringify(result.error))
  for (const [result, app] of [[first.result, a.row], [second.result, b.row]]) {
    assert.deepEqual(result.result.findings.map(row => row.item_id).sort(), posting.items.map(row => row.itemId).sort())
    const ids = result.result.findings.flatMap(row => row.source_ids).filter(id => id.startsWith('application-'))
    assert.ok(ids.length && ids.every(id => id.startsWith(`application-${app.applicationRevisionId}-`)))
  }
  const findings = Object.fromEntries(second.result.result.findings.map(row => [row.item_id, row]))
  for (const [idx, expected] of [[1, 'CONFLICT'], [2, 'EXCLUDED'], [3, 'NEEDS_CONFIRMATION'], [4, 'NEEDS_CONFIRMATION']]) {
    assert.equal(findings[posting.items[idx].itemId].status, expected, JSON.stringify(findings[posting.items[idx].itemId]))
  }
  await section.getByText('조건 충돌', { exact: true }).waitFor()
  await section.getByText('명시 제외', { exact: true }).waitFor()
  await section.getByText(records[1][1], { exact: false }).first().waitFor()
  await section.getByText('3,300,000원 · 24일', { exact: true }).waitFor()
  await captureRelease(page, '04-compare-proposals-mobile', section.getByRole('heading', { name: '제출 제안 비교' }))
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth))

  const pick = posting.items.findIndex(x => findings[x.itemId]?.question)
  assert.ok(pick >= 0)
  const questionCell = section.locator(`td[data-application="${b.row.applicationId}"][data-item="${posting.items[pick].itemId}"]`)
  assert.equal(await questionCell.count(), 1)
  assert.ok((await questionCell.textContent()).includes(findings[posting.items[pick].itemId].question))
  const writes = []
  const watch = req => { if (req.method() === 'POST' && req.url().includes('clarification')) writes.push(req.method()) }
  page.on('request', watch)
  const transfer = questionCell.locator('button')
  assert.equal(await transfer.textContent(), '이 질문으로 조건 협의')
  await transfer.click()
  const form = page.locator('details.question-form[open]')
  const field = form.locator('textarea')
  await field.waitFor({timeout:10000})
  assert.equal(await field.inputValue(), findings[posting.items[pick].itemId].question)
  assert.equal(await form.locator('select').inputValue(), posting.items[pick].itemId)
  await field.fill('확인 후 보낼 수정 질문입니다.')
  assert.equal(await field.inputValue(), '확인 후 보낼 수정 질문입니다.')
  await field.fill('')
  page.off('request', watch)
  assert.deepEqual(writes, [])
  console.log('R5_QUESTION_DRAFT_PASS')
  const secondCell = section.getByRole('columnheader').filter({ hasText: devB.nickname })
  await secondCell.getByRole('button', { name: '이 분석 동의 철회' }).click()
  await secondCell.getByText(/현재 지원서 확인 필요/).waitFor()
  assert.equal((await api(page, '/ai-runs/' + second.run)).error.code, 'AI_ACCESS_REVOKED')
  await arm('timeout')
  const timeout = await begin(page, section, b.row, devB, true)
  assert.equal(timeout.result.error?.code, 'MODEL_TIMEOUT')
  await arm('kill')
  const failed = await begin(page, section, b.row, devB, true)
  assert.equal(failed.result.error?.code, 'MODEL_UNAVAILABLE')
  const revised = await api(devB.page, '/applications/' + b.row.applicationId + '/revisions', 'POST', {
    ...b.input, ...proof(b.row), confirmCurrentPosting: true, quoteAmountWon: 3100000,
  })
  assert.notEqual(revised.applicationRevisionId, b.row.applicationRevisionId)
  await secondCell.getByText('3,100,000원 · 24일', { exact: true }).waitFor()
  assert.equal(await section.getByText('3,300,000원 · 24일', { exact: true }).count(), 0)
  await api(devB.page, '/applications/' + b.row.applicationId + '/withdraw', 'POST', {
    ...proof(revised), reason: '합성 지원 철회',
  })
  assert.equal((await api(page, '/applications/' + b.row.applicationId)).status, 'WITHDRAWN')
  assert.equal((await api(page, '/postings/' + posting.postingId)).status, 'OPEN')

  await page.getByRole('article').filter({ has: page.getByRole('heading', { name: devA.nickname, exact: true }) }).getByRole('button', { name: '지원서 보기' }).click()
  await page.getByLabel('선정 응답 기한 (현지 시각)').fill(futureLocal())
  await page.getByRole('button', { name: '선정 요청 보내기' }).click()
  await page.getByRole('button', { name: '선정 요청 취소' }).waitFor()
  await devA.page.goto(new URL('/team/#/recruitment?tab=applied', home).href)
  await devA.page.getByRole('article').filter({ has: devA.page.getByRole('heading', { name: posting.title, exact: true }) }).getByRole('link', { name: '선정 요청 확인', exact: true }).click()
  await devA.page.getByRole('button', { name: '선정 수락하고 계약 협의 시작' }).click()
  await devA.page.getByRole('link', { name: '계약 협의 열기' }).waitFor()
  await page.getByRole('button', { name: '새로고침', exact: true }).click()
  await page.getByRole('article').filter({ has: page.getByRole('heading', { name: devA.nickname, exact: true }) }).getByRole('button', { name: '지원서 보기' }).click()
  await page.getByRole('link', { name: '계약 협의 열기' }).click()
  await page.getByRole('button', { name: '지원서로 계약 초안 만들기' }).click()
  await page.getByRole('heading', { name: '검수와 지급 조건' }).waitFor()
  for (const [label, value] of [['부가세 처리', 'INCLUDED'], ['착수 방식', 'AGREED_START'], ['검수 시작 조건', 'SUBMISSION']]) await page.locator('label').filter({ hasText: label }).getByRole('combobox').selectOption(value)
  await page.getByLabel('검수 기간 (일)', { exact: true }).fill('5')
  await page.getByLabel('재검수 기간 (일)', { exact: true }).fill('3')
  for (const label of ['지급 조건', '추가 비용 기준', '소스코드와 자료 인도 조건', '오류 대응 조건', '중도 종료 조건']) {
    await page.getByLabel(label, { exact: true }).fill('양측이 합의한 합성 계약 조건입니다.')
  }
  for (const group of await page.getByRole('group', { name: /^검수 기준 · / }).all()) {
    await group.getByLabel('확인 방법').fill('시험 웹에 접속하여 지정한 작업을 실행합니다.')
    await group.getByLabel('예상 결과').fill('화면의 상태와 기능이 계약 내용과 일치합니다.')
    await group.getByLabel('검수 환경').fill('합성 시험 환경')
  }
  await page.getByRole('button', { name: '검수와 지급 조건 저장' }).click()
  await page.getByRole('button', { name: '저장된 계약안 미리보기' }).click()
  await page.getByLabel('상대 응답 기한 (이 기기의 시간대)').fill(futureLocal())
  await page.getByLabel('위 계약안 전체를 확인하고 이 버전으로 제출해요.').check()
  await page.getByRole('button', { name: '계약안 제출' }).click()
  await page.getByRole('button', { name: '제출한 계약안 철회' }).waitFor()
  await devA.page.goto(new URL('/team/#/selected-contract/' + a.row.applicationId, home).href)
  await devA.page.getByLabel('위 계약안 전체를 확인했으며 이 버전에 동의해요.').check()
  await devA.page.getByRole('button', { name: '이 계약안에 동의' }).click()
  await devA.page.getByRole('link', { name: '확정 계약과 납품 화면 열기' }).waitFor()
  await captureRelease(devA.page, '05-confirmed-contract-mobile', devA.page.getByRole('link', { name: '확정 계약과 납품 화면 열기' }))
  const selected = await api(page, '/applications/' + a.row.applicationId + '/latest-selection-offer')
  const confirmed = await api(page, `/workspaces/${selected.workspaceId}/agreement`)
  const currentPosting = await api(page, `/postings/${posting.postingId}`)
  const blockedDelete = await request(page, `/postings/${posting.postingId}`, 'DELETE', {
    expectedPostingVersion: currentPosting.rowVersion, basePostingRevisionId: currentPosting.postingRevisionId, confirmDeletion: true,
  })
  assert.equal(blockedDelete.status(), 409)
  assert.equal((await api(page, `/workspaces/${selected.workspaceId}/agreement`)).snapshotHash, confirmed.snapshotHash)
  const publicDocument = await verifyDocuments({ api, request, home, owner: page, participant: devA.page,
    outsider: outsider.page, draftId, workspace: selected.workspaceId, route: '/selected-contract/' + a.row.applicationId })
  await arm('restart')
  const completed = await finishProject(api, page, devA.page, selected.workspaceId)
  const history = await verifyHistory({ api, request, home, owner: page, participant: devA.page,
    outsider: outsider.page, workspace: selected.workspaceId })
  const feedback = await verifyFeedback({ api, home, owner: page, developer: devA.page,
    outsider: outsider.page, workspace: selected.workspaceId, developerId: devA.id })
  const directDraft = await api(page, '/drafts', 'POST', {
    title: '직접 초대 메뉴 웹', brief: '합성 메뉴 소개 프로젝트', budgetMode: 'NEGOTIABLE', deadlineMode: 'NEGOTIABLE',
    items: [{ title: '계절 메뉴 소개', text: '계절 메뉴와 가격을 공개합니다.', kind: 'FEATURE', audience: 'CUSTOMER', state: 'KNOWN' }],
  })
  const invitation = await api(page, '/drafts/' + directDraft.draftId + '/direct-invitations', 'POST', {
    developerLoginId: devB.loginId, expectedDraftVersion: directDraft.rowVersion, scopeHash: directDraft.scopeHash,
  })
  const accepted = await api(devB.page, '/invitations/' + invitation.invitationId + '/accept', 'POST', { snapshotHash: invitation.snapshotHash })
  const route = '/initial-contract/' + invitation.invitationId
  await devB.page.goto(new URL('/team/#' + route, home).href)
  await devB.page.getByText('계절 메뉴 소개', { exact: true }).waitFor()
  await captureRelease(devB.page, '08-direct-invitation-mobile', devB.page.getByText('계절 메뉴 소개', { exact: true }).first())
  const directDocument = await verifyDocuments({ api, request, home, owner: page, participant: devB.page,
    outsider: outsider.page, draftId: directDraft.draftId, workspace: accepted.workspaceId, route })
  assert.deepEqual(errors, [])
  console.log('TEAM_COMPARE_CHROME_PASS', JSON.stringify({ first: first.run, second: second.run, timeout: timeout.run,
    failure: failed.run, posting: posting.postingId, owner: owner.id, winner: a.row.applicationId, workspace: selected.workspaceId,
    consultation, recommendation: recommendation.aiRunId, publicDocument, directDocument, history, feedback, ...completed }))
} finally {
  await browser?.close()
  await server.close()
}

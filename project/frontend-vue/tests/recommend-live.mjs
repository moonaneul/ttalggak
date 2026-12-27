import { setupProfile } from './profile-setup.mjs'
import assert from 'node:assert/strict'
import { captureRelease } from './release-capture.mjs'
import { randomUUID } from 'node:crypto'
import { createRequire } from 'node:module'
import { createServer } from 'vite'

const require = createRequire(import.meta.url)
const { chromium } = require(process.env.DL_PLAYWRIGHT || 'playwright')
const java = new URL(process.argv[2])
const relay = new URL(process.env.TEST_MODEL_RELAY_URL)
for (const url of [java, relay]) {
  assert.equal(url.hostname, '127.0.0.1')
  assert.equal(url.protocol, 'http:')
}
const server = await createServer({
  server: { host: '127.0.0.1', port: 0, hmr: false, proxy: { '/api': { target: java.origin } } },
})
await server.listen()
const home = server.resolvedUrls.local[0]
let browser

async function api(page, path, method = 'GET', data) {
  const headers = {}
  if (method !== 'GET') {
    const response = await page.request.get(new URL('/api/v1/csrf', home).href)
    const csrf = (await response.json()).data
    headers[csrf.headerName] = csrf.token
    headers['Idempotency-Key'] = randomUUID()
  }
  const result = await page.request.fetch(new URL('/api/v1' + path, home).href, { method, data, headers })
  assert.ok(result.ok(), method + ' ' + path + ' HTTP ' + result.status() + ' ' + await result.text())
  return (await result.json()).data
}

async function account(nickname, visible, optedIn = visible) {
  const page = await browser.newPage({ viewport: { width: 390, height: 844 } })
  page.setDefaultTimeout(18000)
  const loginId = 'rec_' + randomUUID().replaceAll('-', '').slice(0, 10)
  const password = 'Synthetic-recommend-Chrome!'
  const policy = await api(page, '/registration-policy')
  const user = await api(page, '/members', 'POST', { loginId, password, nickname, termsVersion: policy.terms.version, privacyVersion: policy.privacy.version })
  await api(page, '/sessions', 'POST', { loginId, password })
  await setupProfile((method, path, body) => api(page, path, method, body), {
    headline: '고객 온라인 예약 접수 개발', bio: '합성 업무 기록', matchingOptIn: optedIn, isPublic: visible,
    title: '온라인 예약 접수 웹',
    summary: '고객 온라인 예약 접수 화면을 구현했습니다. 점주가 예약을 확인하고 승인할 수 있습니다.',
  })
  return { page, id: user.memberId }
}

async function publish(page, title) {
  const draft = await api(page, '/drafts', 'POST', {
    title, brief: '식당 고객 온라인 예약 접수 화면을 만들어 주세요.',
    budgetMode: 'AMOUNT', budgetAmountWon: 3000000, deadlineMode: 'NEGOTIABLE', desiredCompletionDate: null,
    items: [{ itemId: null, itemKey: null, title: '온라인 예약 접수', text: '고객 온라인 예약 접수 화면을 구현합니다.',
      kind: 'FEATURE', audience: 'CUSTOMER', state: 'KNOWN' }],
  })
  return api(page, '/postings', 'POST', {
    draftId: draft.draftId, expectedDraftVersion: draft.rowVersion,
    recruitDeadline: new Date(Date.now() + 72 * 3600000).toISOString(), confirmPublicContent: true,
  })
}

async function openOwnPosting(page, postingId, title, section = 'recommendations') {
  await page.goto(new URL('/team/#/postings/' + postingId + '/' + section, home).href)
  await page.getByRole('heading', { name: title, exact: true }).waitFor()
  return page.locator('main')
}

async function arm(mode) {
  const response = await fetch(new URL('/arm/' + mode, relay), {
    method: 'POST', headers: { Authorization: 'Bearer ' + process.env.TEST_MODEL_RELAY_TOKEN },
  })
  assert.ok(response.ok)
}

async function start(page, panel, postingId, label) {
  const action = panel.getByRole('button', { name: label, exact: true })
  await action.waitFor()
  assert.equal(await action.isEnabled(), false)
  await panel.getByRole('checkbox', { name: '개발자 추천을 위한 데이터 이용에 동의합니다.' }).check()
  const url = '/api/v1/postings/' + postingId + '/recommendations'
  const submitted = page.waitForResponse(r => new URL(r.url()).pathname === url && r.request().method() === 'POST')
  await action.click()
  const accepted = await submitted
  assert.equal(accepted.status(), 202, await accepted.text())
  const id = (await accepted.json()).data.aiRunId
  const finished = await page.waitForResponse(async response => {
    if (!response.ok() || response.request().method() !== 'GET' || new URL(response.url()).pathname !== url) return false
    const job = (await response.json()).data.job
    return job?.aiRunId === id && ['SUCCEEDED', 'FAILED', 'STALE'].includes(job.status)
  }, { timeout: 46000 })
  return (await finished.json()).data
}

async function checkDraftNavigation(page, panel) {
  const toggle = page.getByRole('button', { name: '전체 메뉴 보기', exact: true })
  await toggle.press('Enter')
  await page.keyboard.press('Tab')
  const first = page.getByRole('navigation', { name: '주요 메뉴' }).getByRole('link', { name: '내 작업', exact: true })
  assert.ok(await first.evaluate(el => el === document.activeElement))
  await page.keyboard.press('Shift+Tab')
  assert.ok(await page.locator('.nav-toggle').evaluate(el => el === document.activeElement))
  await page.keyboard.press('Tab')
  await page.keyboard.press('Escape')
  await toggle.waitFor()
  assert.ok(await toggle.evaluate(el => el === document.activeElement))

  const field = panel.getByRole('textbox', { name: '지원 요청 메시지', exact: true })
  const original = await field.inputValue()
  const dialogs = []
  const dismiss = async dialog => { dialogs.push(dialog.type()); await dialog.dismiss() }
  page.on('dialog', dismiss)
  try {
    for (const action of [panel.getByRole('link', { name: '프로필·프로젝트', exact: true }),
      panel.getByRole('button', { name: '새로고침', exact: true })]) {
      await action.click()
      await page.waitForFunction(() => document.activeElement?.matches('textarea[id^="invite-"]'))
      assert.equal(await field.inputValue(), original)
    }
    assert.deepEqual(dialogs, ['confirm', 'confirm'])
  } finally { page.off('dialog', dismiss) }
}

try {
  browser = await chromium.launch({ executablePath: process.env.DL_CHROME, headless: true })
  const owner = await account('추천 검증 의뢰인', true)
  const dev = await account('합성 예약 개발자', true)
  const hidden = await account('비공개 개발자', false, true)
  const optout = await account('추천 미동의 개발자', true, false)
  const errors = []
  for (const { page } of [owner, dev]) page.on('pageerror', error => errors.push(error.message))
  const posting = await publish(owner.page, '식당 온라인 예약 테스트')
  const panel = await openOwnPosting(owner.page, posting.postingId, posting.title)
  const first = await start(owner.page, panel, posting.postingId, 'AI 추천 실행')
  assert.equal(first.job.status, 'SUCCEEDED', JSON.stringify(first.job.error))
  assert.deepEqual(first.developers.map(row => row.memberId), [dev.id])
  assert.ok(first.job.result.candidates[0].source_ids.some(id => id.startsWith('experience-')))
  await panel.getByRole('heading', { name: '합성 예약 개발자' }).waitFor()
  await captureRelease(owner.page, '02-recommend-evidence-mobile', panel.getByRole('heading', { name: '합성 예약 개발자' }))
  await panel.getByRole('button', { name: '지원 요청', exact: true }).click()
  await owner.page.getByRole('textbox', { name: '지원 요청 메시지' }).fill('예약 접수 화면 개발에 지원해 주세요.')
  await checkDraftNavigation(owner.page, panel)
  const hours = panel.getByRole('spinbutton', { name: '응답 기한(시간)', exact: true })
  assert.equal(await hours.inputValue(), '48')
  await hours.fill('24')
  const [invited] = await Promise.all([
    owner.page.waitForResponse(r => r.request().method() === 'POST' &&
      new URL(r.url()).pathname.endsWith('/support-invitations')),
    owner.page.getByRole('button', { name: '지원 요청 보내기' }).click(),
  ])
  assert.ok(invited.ok(), await invited.text())
  const invitation = (await invited.json()).data
  assert.equal(invitation.responseHours, 24)
  assert.equal(invitation.status, 'PENDING')
  assert.ok(Math.abs(Date.parse(invitation.expiresAt) - Date.now() - 86400000) < 60000)
  await owner.page.getByText('지원 요청을 보냈어요.', { exact: false }).waitFor()
  let list = await api(owner.page, '/postings/' + posting.postingId + '/applications')
  assert.equal(list.items.length, 0)

  await dev.page.goto(new URL('/team/#/requests', home).href)
  await dev.page.getByText('예약 접수 화면 개발에 지원해 주세요.', { exact: true }).waitFor()
  const shortened = await api(owner.page, '/support-invitations/' + invitation.invitationId, 'PATCH', {
    expectedVersion: invitation.rowVersion, responseHours: 1,
  })
  assert.ok(Date.parse(shortened.expiresAt) < Date.parse(invitation.expiresAt))
  const deadline = await dev.page.evaluate(at => new Date(at).toLocaleString('ko-KR', { timeZone: 'Asia/Seoul' }), shortened.expiresAt)
  await dev.page.getByText('응답 기한 ' + deadline, { exact: true }).waitFor({ timeout: 30000 })
  await dev.page.getByRole('link', { name: '공고 확인 후 지원' }).click()
  await dev.page.getByRole('button', { name: '지원하기', exact: true }).click()
  await dev.page.getByLabel('견적 (원)', { exact: true }).fill('3000000')
  await dev.page.getByLabel('작업 기간 (일)', { exact: true }).fill('21')
  await dev.page.getByRole('group', { name: '온라인 예약 접수', exact: true }).getByLabel('작업 범위').selectOption('INCLUDED')
  await dev.page.getByLabel('구현 내용 또는 협의 사항', { exact: true }).fill('손님 예약 접수와 점주 승인 화면을 구현합니다.')
  await dev.page.getByLabel('작업 계획', { exact: true }).fill('예약 접수와 점주 관리 화면을 개발합니다.')
  await dev.page.getByLabel('추가 비용 조건', { exact: true }).fill('확정 범위 외 기능은 별도로 협의합니다.')
  await dev.page.getByRole('button', { name: '지원서 제출', exact: true }).click()
  await dev.page.getByText('지원서를 제출했어요.', { exact: true }).waitFor()
  await dev.page.getByRole('heading', { name: '내 지원서', exact: true }).waitFor()
  await captureRelease(dev.page, '03-developer-submission-mobile')
  list = await api(owner.page, '/postings/' + posting.postingId + '/applications')
  assert.equal(list.items.length, 1)
  assert.equal(list.items[0].route, 'AI_RECOMMENDATION_INVITE')
  assert.equal(list.items[0].applicantId, dev.id)
  await openOwnPosting(owner.page, posting.postingId, posting.title, 'applications')
  await owner.page.getByRole('button', { name: '지원서 보기', exact: true }).click()
  await owner.page.getByText('예약 접수와 점주 관리 화면을 개발합니다.', { exact: false }).waitFor()
  assert.ok(await owner.page.evaluate(() => document.documentElement.scrollWidth <= innerWidth))

  const consentPosting = await publish(owner.page, '추천 동의 철회 검증')
  const consentPanel = await openOwnPosting(owner.page, consentPosting.postingId, consentPosting.title)
  const revocable = await start(owner.page, consentPanel, consentPosting.postingId, 'AI 추천 실행')
  assert.equal(revocable.job.status, 'SUCCEEDED')
  assert.ok(revocable.developers.some(candidate => candidate.memberId === dev.id))
  await consentPanel.getByRole('button', { name: '이 추천 동의 철회', exact: true }).click()
  await consentPanel.getByText('이번 추천의 동의를 철회했어요.', { exact: true }).waitFor()
  assert.deepEqual((await api(owner.page, '/postings/' + consentPosting.postingId + '/recommendations')).developers, [])
  const revoked = await api(owner.page, '/ai-runs/' + revocable.job.aiRunId)
  assert.equal(revoked.status, 'STALE')
  assert.equal(revoked.result, null)
  assert.equal(revoked.error?.code, 'AI_ACCESS_REVOKED')

  const second = await publish(owner.page, '추천 실패 후 직접 탐색 테스트')
  const failurePanel = await openOwnPosting(owner.page, second.postingId, second.title)
  await arm('timeout')
  const timedOut = await start(owner.page, failurePanel, second.postingId, 'AI 추천 실행')
  assert.equal(timedOut.job.error?.code, 'MODEL_TIMEOUT')
  await arm('kill')
  const failed = await start(owner.page, failurePanel, second.postingId, 'AI 추천 실행')
  assert.equal(failed.job.error?.code, 'MODEL_UNAVAILABLE')
  assert.equal((await api(owner.page, '/postings/' + second.postingId)).status, 'OPEN')
  await owner.page.getByLabel('개발자 ID로 찾기').fill(dev.id)
  await owner.page.getByRole('button', { name: '공개 프로필 조회', exact: true }).click()
  const manual = owner.page.getByRole('article', { name: '공개 개발자 프로필' })
  await manual.getByText('고객 온라인 예약 접수 개발', { exact: true }).waitFor()
  await manual.getByLabel('직접 지원 요청 메시지').fill('추천 모델 장애 후 수동 지원 요청을 확인합니다.')
  await manual.getByRole('button', { name: '직접 지원 요청 보내기' }).click()
  await owner.page.getByText('지원 요청을 보냈어요.', { exact: true }).waitFor()
  assert.deepEqual(errors, [])
  console.log('TEAM_RECOMMEND_CHROME_PASS', JSON.stringify({
    run: first.job.aiRunId, revoked: revocable.job.aiRunId, timeout: timedOut.job.aiRunId, failure: failed.job.aiRunId,
    posting: posting.postingId, secondPosting: second.postingId,
    developer: dev.id, owner: owner.id, hidden: hidden.id, optout: optout.id,
  }))
} finally {
  await browser?.close()
  await server.close()
}

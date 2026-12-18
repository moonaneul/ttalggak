import assert from 'node:assert/strict'
import { captureRelease } from './release-capture.mjs'
import { completionDate } from './completion-date.mjs'
import { createHash, randomUUID } from 'node:crypto'
import { createRequire } from 'node:module'
import { createServer } from 'vite'

const require = createRequire(import.meta.url)
const { chromium } = require(process.env.DL_PLAYWRIGHT || 'playwright')
const target = new URL(process.argv[2])
assert.equal(target.hostname, '127.0.0.1')
assert.equal(target.protocol, 'http:')
const relay = new URL(process.env.TEST_MODEL_RELAY_URL)
assert.equal(relay.hostname, '127.0.0.1')
assert.equal(relay.protocol, 'http:')
const server = await createServer({
  server: { host: '127.0.0.1', port: 0, proxy: { '/api': { target: target.origin } } },
})
await server.listen()

const loginId = 'consult_' + randomUUID().replaceAll('-', '').slice(0, 12)
const password = 'Synthetic-consult-chrome-test!'
const manualTitle = '영업시간 표시'
const excludedTitle = '자동 알림'
const answer = '방문 2시간 전까지 고객이 직접 취소할 수 있어야 합니다.'
const dueDate = new Date(Date.now() + 30 * 86400000).toISOString().slice(0, 10)
let browser

async function readResponse(page, method, path, action) {
  const waiting = page.waitForResponse(r => r.request().method() === method && path.test(new URL(r.url()).pathname))
  const [response] = await Promise.all([waiting, action()])
  assert.ok(response.ok(), method + ' ' + path + ' HTTP ' + response.status())
  return (await response.json()).data
}

async function arm(mode) {
  const result = await fetch(new URL('/arm/' + mode, relay), {
    method: 'POST', headers: { Authorization: 'Bearer ' + process.env.TEST_MODEL_RELAY_TOKEN },
  })
  assert.ok(result.ok, 'Test relay did not accept the requested model condition')
}

async function verifyShortAnswers(page, panel, consult) {
  await page.getByRole('button', { name: '새 의뢰 작성' }).click()
  await page.getByLabel('의뢰 제목', { exact: true }).fill('합성 공방 예약 홈페이지')
  await page.getByLabel('의뢰 내용', { exact: true }).fill('예약 문자 발송 기능을 넣을지는 아직 미정입니다.')
  await readResponse(page, 'POST', /\/api\/v1\/drafts$/, () =>
    page.getByRole('button', { name: '의뢰 초안 저장' }).click())
  const first = await consult('AI 상담 시작')
  assert.equal(first.status, 'SUCCEEDED', JSON.stringify(first.error))
  const questions = first.result.questions
  const budget = questions.find(q => q.question_id === 'q-budget')
  const period = questions.find(q => q.question_id === 'q-delivery_date')
  const detail = questions.find(q => q !== budget && q !== period && /문자/.test(q.question))
  assert.ok(budget && period && detail, 'A tentative feature, budget and deadline each need clarification')
  const replies = new Map([
    [detail, '네 그랬으면 좋겠어요'],
    [budget, '얼마정도 드나요 이정도 만들려면?'],
    [period, '3달 내에 되었으면 좋겠어요'],
  ])
  for (const [q, reply] of replies) {
    await panel.getByRole('textbox').nth(questions.indexOf(q)).fill(reply)
  }
  await readResponse(page, 'POST', /\/consultation-answers$/, () =>
    panel.getByRole('button', { name: '답변 저장' }).click())
  await panel.getByText('저장한 답변 보기', { exact: true }).waitFor()
  const second = await consult('다시 상담하기')
  assert.equal(second.status, 'SUCCEEDED', JSON.stringify(second.error))
  assert.ok(second.result.questions.every(q => ![budget.question_id, period.question_id].includes(q.question_id)))
  const suggestions = second.result.suggested_items
  const rawReplies = [...replies.values()]
  assert.ok(suggestions.every(item => !rawReplies.includes(item.title) && !rawReplies.includes(item.text)))
  const answerSource = q => 'answer-' + createHash('sha256').update(first.aiRunId + ':' + q.question_id).digest('hex')
  const features = suggestions.filter(i => i.kind === 'FEATURE' && i.source_ids.includes(answerSource(detail)))
  assert.equal(features.length, 1, 'One opt-in must correspond to one source-backed feature')
  assert.equal(features[0].state, 'KNOWN')
  assert.match(features[0].title, /문자/)
  assert.doesNotMatch(features[0].title, /미정|좋겠|넣을지/)
  await panel.getByRole('heading', { name: '초안에 넣을 항목' }).waitFor()
  assert.equal(await panel.locator('.consult-item input:checked').count(), 0)
  for (const [q, state, text] of [[budget, 'UNDECIDED', /견적/], [period, 'KNOWN', /3\s*개월\s*이내/]]) {
    const item = suggestions.find(entry => entry.item_key === q.question_id.slice(2))
    assert.equal(item?.kind, 'CONDITION')
    assert.deepEqual(item.source_ids, [answerSource(q)])
    assert.equal(item.state, state)
    assert.match(item.text, text)
    const card = panel.locator('.consult-item').filter({ hasText: item.title })
    assert.equal(await card.locator('select').count(), 0)
    await card.locator('details summary').click()
    const evidence = card.locator('.consult-evidence')
    await evidence.getByText(q.question, { exact: false }).waitFor()
    assert.ok((await evidence.innerText()).includes(replies.get(q)))
    assert.doesNotMatch(await card.innerText(), /answer-[a-f0-9]{32}/)
    await card.locator('input[type=checkbox]').check()
  }
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
  await captureRelease(page, 'consult-conditions-mobile', panel.locator('.consult-item').filter({ hasText: /견적/ }).first())
  const applied = await readResponse(page, 'POST', /\/consultation-results\/apply$/, () =>
    panel.getByRole('button', { name: '선택 항목만 초안에 반영' }).click())
  assert.equal(applied.draft.items.length, 2)
  for (const entry of applied.draft.items) {
    const original = suggestions.find(item => item.item_key === entry.itemKey)
    assert.ok(['budget', 'delivery_date'].includes(entry.itemKey))
    assert.equal(entry.text, original.text)
    assert.equal(entry.state, original.state)
    assert.equal(entry.kind, 'CONDITION')
    assert.equal(entry.audience, 'COMMON')
  }
  assert.equal(applied.draft.budgetAmountWon, null)
  assert.equal(applied.draft.desiredCompletionDate, null)
  await page.getByRole('group', { name: '의뢰 항목 2' }).waitFor()
  for (const index of [1, 2]) {
    const row = page.getByRole('group', { name: '의뢰 항목 ' + index })
    assert.equal(await row.getByLabel('이용 대상').count(), 0)
    assert.equal(await row.getByLabel('항목 내용').inputValue(), applied.draft.items[index - 1].text)
  }
  await page.reload()
  const reopened = await readResponse(page, 'GET', /\/api\/v1\/drafts\/\d+$/, () =>
    page.getByRole('button', { name: '합성 공방 예약 홈페이지 열기', exact: true }).click())
  assert.equal(reopened.draftId, applied.draft.draftId)
  assert.deepEqual(reopened.items, applied.draft.items)
  assert.equal(reopened.consultationAnswers.length, replies.size)
  for (const [q, reply] of replies) {
    const stored = reopened.consultationAnswers.find(a => a.questionId === q.question_id)
    assert.equal(String(stored?.aiRunId), String(first.aiRunId))
    assert.equal(stored.questionText, q.question)
    assert.equal(stored.answerText, reply)
  }
  await page.getByRole('group', { name: '의뢰 항목 2' }).waitFor()
  assert.equal(await page.getByLabel('이용 대상').count(), 0)
  return { shortDraftId: reopened.draftId, shortRuns: [first.aiRunId, second.aiRunId] }
}

try {
  browser = await chromium.launch({ executablePath: process.env.DL_CHROME, headless: true })
  const page = await browser.newPage({ viewport: { width: 390, height: 844 } })
  page.setDefaultTimeout(18000)
  const errors = []
  let postingRequests = 0
  page.on('pageerror', error => errors.push(error.message))
  page.on('request', req => {
    if (req.method() === 'POST' && new URL(req.url()).pathname === '/api/v1/postings') postingRequests++
  })
  await page.goto(new URL('/team/#/signup/local', server.resolvedUrls.local[0]).href)
  await page.getByLabel('아이디', { exact: true }).fill(loginId)
  await page.getByLabel('비밀번호', { exact: true }).fill(password)
  await page.getByLabel('닉네임', { exact: true }).fill('합성 상담 의뢰인')
  await page.getByLabel('이용약관에 동의합니다.', { exact: true }).check()
  await page.getByLabel('개인정보 안내에 동의합니다.', { exact: true }).check()
  const member = await readResponse(page, 'POST', /\/api\/v1\/members$/, () =>
    page.getByRole('button', { name: '가입하기' }).click())
  await page.getByText('가입했습니다. 로그인해 주세요.', { exact: false }).waitFor()
  await page.getByLabel('아이디', { exact: true }).fill(loginId)
  await page.getByLabel('비밀번호', { exact: true }).fill(password)
  await page.getByRole('button', { name: '로그인', exact: true }).click()
  await page.getByRole('link', { name: '의뢰와 초대', exact: true }).click()
  const panel = page.getByRole('group', { name: '의뢰 상담' })
  const short = await verifyShortAnswers(page, panel, consult)
  assert.equal(postingRequests, 0)
  await page.getByRole('button', { name: '새 의뢰 작성' }).click()
  await page.getByLabel('의뢰 제목', { exact: true }).fill('합성 식당 예약 웹')
  await page.getByLabel('의뢰 내용', { exact: true }).fill('동네 식당 웹에 메뉴 소개와 고객 온라인 예약 접수를 넣어 주세요. 고객이 방문 몇 시간 전까지 취소할 수 있는지는 아직 미정입니다. 자동 알림은 이번 계약에서 제외합니다.')
  await page.getByLabel('예산 방식').selectOption('AMOUNT')
  await page.getByLabel('예산 (원)', { exact: true }).fill('3000000')
  await page.getByLabel('희망 납기').selectOption('DATE')
  const completion = completionDate(page)
  await completion.year.focus()
  await page.keyboard.type(dueDate.replaceAll('-', ''))
  assert.equal(await completion.value(), dueDate)
  for (const [index, title, description, state] of [
    [1, manualTitle, '매장의 영업시간을 공개합니다.', 'KNOWN'],
    [2, excludedTitle, '이번 계약에 포함하지 않습니다.', 'EXCLUDED'],
  ]) {
    await page.getByRole('button', { name: '의뢰 항목 추가' }).click()
    const item = page.getByRole('group', { name: '의뢰 항목 ' + index })
    await item.getByLabel('항목 이름', { exact: true }).fill(title)
    await item.getByLabel('범위 상태').selectOption(state)
    await item.getByLabel('항목 내용', { exact: true }).fill(description)
  }
  const saved = await readResponse(page, 'POST', /\/api\/v1\/drafts$/, () =>
    page.getByRole('button', { name: '의뢰 초안 저장' }).click())
  await page.getByText('의뢰 초안을 저장했어요.').waitFor()
  async function consult(button) {
    const action = panel.getByRole('button', { name: button, exact: true })
    await action.waitFor()
    assert.equal(await action.isEnabled(), false, 'Every run requires explicit consent')
    await panel.getByRole('checkbox', { name: /이번 AI 상담에 동의/ }).check()
    const accepted = await readResponse(page, 'POST', /\/consultations$/, () => action.click())
    const response = await page.waitForResponse(async r => {
      if (r.request().method() !== 'GET' || !r.ok() ||
          new URL(r.url()).pathname !== '/api/v1/ai-runs/' + accepted.aiRunId) return false
      const body = (await r.json()).data
      return ['SUCCEEDED', 'FAILED', 'STALE'].includes(body.status)
    }, { timeout: 52000 })
    return (await response.json()).data
  }
  const first = await consult('AI 상담 시작')
  assert.equal(first.status, 'SUCCEEDED', JSON.stringify(first.error))
  assert.ok(first.result.questions.some(q => q.question.includes('취소')), 'The unresolved cancellation condition needs a question')
  await panel.getByRole('textbox', { name: /취소/ }).first().fill(answer)
  await readResponse(page, 'POST', /\/consultation-answers$/, () =>
    panel.getByRole('button', { name: '답변 저장' }).click())
  await panel.getByText('저장한 답변 보기', { exact: true }).click()
  await panel.getByText(new RegExp(answer.replace('.', '\\.'))).waitFor()
  const second = await consult('다시 상담하기')
  assert.equal(second.status, 'SUCCEEDED', JSON.stringify(second.error))
  assert.notEqual(first.aiRunId, second.aiRunId)
  assert.equal(second.result.questions.some(q => /취소.*(몇 시간|시간 전|언제까지)/.test(q.question)), false)
  await panel.getByRole('heading', { name: '초안에 넣을 항목' }).waitFor()
  await captureRelease(page, '01-consult-apply-mobile', panel.getByRole('heading', { name: '초안에 넣을 항목' }))
  const cancellation = second.result.suggested_items.find(item =>
    item.state === 'KNOWN' && /취소/.test(item.title + ' ' + item.text) && /2\s*시간/.test(item.text))
  assert.ok(cancellation?.source_ids?.length, 'Answered cancellation was not grounded in the new result')
  const choices = second.result.suggested_items.filter(item => item.state !== 'EXCLUDED')
  assert.ok(choices.length >= 2, 'Explicit selection should leave at least one other candidate unused')
  const checkboxes = panel.locator('.consult-item input[type=checkbox]')
  assert.deepEqual(await checkboxes.evaluateAll(inputs => inputs.map(input => input.disabled)),
    second.result.suggested_items.map(item => item.state === 'EXCLUDED'))
  const selected = checkboxes.nth(second.result.suggested_items.indexOf(cancellation))
  await selected.check()
  assert.equal(await panel.locator('.consult-item input:checked').count(), 1)
  const applied = await readResponse(page, 'POST', /\/consultation-results\/apply$/, () =>
    panel.getByRole('button', { name: '선택 항목만 초안에 반영' }).click())
  assert.deepEqual(applied.appliedItems.map(item => item.sourceItemId), [cancellation.item_id])
  assert.equal(applied.draft.items.length, saved.items.length + 1)
  assert.equal(applied.draft.items.find(item => item.title === excludedTitle).state, 'EXCLUDED')
  assert.equal(applied.draft.items.find(item => item.title === manualTitle).state, 'KNOWN')
  assert.equal(applied.draft.budgetAmountWon, saved.budgetAmountWon)
  assert.equal(applied.draft.desiredCompletionDate, dueDate)
  assert.equal(postingRequests, 0)
  await page.getByRole('group', { name: '의뢰 항목 3' }).waitFor()

  const longBrief = saved.brief + ' ' + [
    '점주는 한눈에 예약이 몰린 날짜를 확인하고 전날에 손님 수를 다시 검토합니다.',
    '예약 변경과 취소 절차를 화면 안내로 구분하고 운영자가 접수 내역을 확인합니다.',
    '단체 좌석과 일반 좌석의 문의 흐름을 구분하며, 휴무일은 공개 화면에 별도로 표시합니다.',
    '희망 사항과 이미 결정된 범위를 구분해 주세요. 외부 결제와 자동 알림은 이번에 제외합니다.',
  ].join(' ').repeat(6)
  await page.getByLabel('의뢰 내용', { exact: true }).fill(longBrief)
  for (const [index, title, text] of [
    [4, '휴무일 공지', '매장에서 정한 휴무일을 공개합니다.'],
    [5, '좌석 수 안내', '단체와 일반 예약의 좌석 수를 보여줍니다.'],
    [6, '예약 확인 화면', '점주가 날짜별 예약 내역을 확인합니다.'],
  ]) {
    await page.getByRole('button', { name: '의뢰 항목 추가' }).click()
    const item = page.getByRole('group', { name: '의뢰 항목 ' + index })
    await item.getByLabel('항목 이름', { exact: true }).fill(title)
    await item.getByLabel('범위 상태').selectOption('KNOWN')
    await item.getByLabel('항목 내용', { exact: true }).fill(text)
  }
  const longDraft = await readResponse(page, 'PATCH', /\/api\/v1\/drafts\/\d+$/, () =>
    page.getByRole('button', { name: '의뢰 초안 저장' }).click())
  assert.equal(longDraft.items.filter(item => item.state === 'KNOWN').length, 5)
  assert.ok(longDraft.brief.length >= 900)
  await arm('timeout')
  const timedOut = await consult(/^(AI 상담 시작|다시 상담하기)$/)
  assert.equal(timedOut.error?.code, 'MODEL_TIMEOUT')
  await panel.getByRole('alert').filter({ hasText: '상담 응답 시간이 지났어요.' }).waitFor()
  await arm('kill')
  const unavailable = await consult('다시 상담하기')
  assert.equal(unavailable.error?.code, 'MODEL_UNAVAILABLE')
  await panel.getByRole('alert').filter({ hasText: '지금 AI 상담을 연결할 수 없어요.' }).waitFor()
  assert.equal(await page.getByLabel('예산 (원)', { exact: true }).inputValue(), '3000000')
  assert.equal(await completion.value(), dueDate)
  assert.equal(await page.getByLabel('항목 이름', { exact: true }).count(), 6)
  assert.equal(postingRequests, 0)

  await page.getByLabel('의뢰 내용', { exact: true }).fill(longDraft.brief + ' 운영자가 예약 현황을 직접 검토합니다.')
  const manualUpdate = await readResponse(page, 'PATCH', /\/api\/v1\/drafts\/\d+$/, () =>
    page.getByRole('button', { name: '의뢰 초안 저장' }).click())
  assert.deepEqual(manualUpdate.items.map(item => item.title), longDraft.items.map(item => item.title))
  assert.equal(manualUpdate.items.find(item => item.title === excludedTitle).state, 'EXCLUDED')
  assert.equal(manualUpdate.budgetAmountWon, saved.budgetAmountWon)
  await page.getByText('의뢰 초안을 저장했어요.').waitFor()

  const deadline = new Date(Date.now() + 3 * 86400000)
  const local = new Date(deadline.getTime() - deadline.getTimezoneOffset() * 60000)
  await page.getByLabel('모집 마감 (현지 시각)', { exact: true }).fill(local.toISOString().slice(0, 16))
  await page.getByRole('checkbox', { name: /닉네임과 저장한 의뢰 내용/ }).check()
  await readResponse(page, 'POST', /\/api\/v1\/postings$/, () =>
    page.getByRole('button', { name: '공고 등록', exact: true }).click())
  await page.getByText('공고를 등록했어요.', { exact: false }).waitFor()
  assert.equal(postingRequests, 1)
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
  assert.deepEqual(errors, [])
  console.log('TEAM_CONSULT_CHROME_PASS', JSON.stringify({
    ...short,
    memberId: member.memberId, draftId: saved.draftId, confirmedLongItems: 5, longBriefLength: longDraft.brief.length, runs: [first.aiRunId, second.aiRunId, timedOut.aiRunId, unavailable.aiRunId],
  }))
} finally {
  await browser?.close()
  await server.close()
}

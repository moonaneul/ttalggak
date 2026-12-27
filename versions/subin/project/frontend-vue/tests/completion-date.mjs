import assert from 'node:assert/strict'

export function completionDate(page) {
  const group = page.getByRole('group', { name: '희망 완료일', exact: true })
  const [year, month, day] = ['연도', '월', '일'].map(part => group.getByLabel('희망 완료일 ' + part, { exact: true }))
  const value = async () => (await Promise.all([year, month, day].map(field => field.inputValue()))).join('-')
  return { group, year, month, day, value }
}

export async function verifyCompletionDate(page, measure) {
  await page.setViewportSize({ width: 320, height: 844 })
  await page.getByLabel('희망 납기').selectOption('DATE')
  const { group, year, month, day, value } = completionDate(page)
  const focused = field => field.evaluate(input => input === document.activeElement)
  const valid = () => group.evaluate(el => !el.querySelector('input:invalid'))
  await year.focus()
  await page.keyboard.type('2027')
  assert.ok(await focused(month), 'Four year digits should move focus to the month')
  await page.keyboard.type('02')
  assert.ok(await focused(day), 'Two month digits should move focus to the day')
  await page.keyboard.type('29')
  assert.equal(await value(), '2027-02-29')
  assert.equal(await valid(), false)
  assert.equal(await day.getAttribute('aria-invalid'), 'true')
  await page.getByRole('button', { name: '의뢰 초안 저장' }).click()
  assert.ok(await focused(day), 'The form should reject February 29 in a non-leap year')

  await year.press('Control+a')
  await page.keyboard.type('2028')
  assert.equal(await value(), '2028-02-29')
  assert.ok(await valid())
  await year.focus()
  // Do not read or overwrite the system clipboard.
  await year.evaluate(input => {
    const clipboardData = new DataTransfer()
    clipboardData.setData('text/plain', '2027-02-10')
    input.dispatchEvent(new ClipboardEvent('paste', { clipboardData, bubbles: true, cancelable: true }))
  })
  assert.equal(await value(), '2027-02-10')
  assert.ok(await valid())
  await measure(page, group, 'completion-date', 320)

  const open = group.getByRole('button', { name: '희망 완료일 달력 열기' })
  const calendar = page.getByRole('dialog', { name: '희망 완료일 선택' })
  const button = name => calendar.getByRole('button', { name, exact: true })
  await open.click()
  await button('다음 달').click()
  await button('2027년 3월 14일').waitFor()
  await page.keyboard.press('Escape')
  await calendar.waitFor({ state: 'hidden' })
  assert.equal(await value(), '2027-02-10')
  await open.click()
  await button('2027년 2월 14일').waitFor()
  await button('다음 달').click()
  await button('이전 달').click()
  await measure(page, calendar, 'completion-calendar', 320)
  assert.ok(await calendar.evaluate(el => {
    const bounds = el.getBoundingClientRect()
    const days = Array.from(el.querySelectorAll('[data-day]'), day => day.getBoundingClientRect())
    const separate = days.every((box, i) => !i || days[i - 1].top !== box.top || days[i - 1].right <= box.left)
    return separate && bounds.left >= 0 && bounds.right <= innerWidth && el.scrollWidth <= el.clientWidth
  }), 'All calendar columns must fit on a 320px screen')
  await button('2027년 2월 14일').click()
  await calendar.waitFor({ state: 'hidden' })
  assert.equal(await value(), '2027-02-14')
  assert.ok(await valid())
}

export async function verifyPostingDates(page, origin, measure) {
  const posting = {
    postingId: '80', postingRevisionId: '81', rowVersion: 1, status: 'OPEN', items: [],
    title: '완료일 확인', brief: '달력을 이용해 주세요.', budgetMode: 'NEGOTIABLE',
    deadlineMode: 'DATE', desiredCompletionDate: '2027-12-31',
  }
  let submitted
  const reply = data => route => route.fulfill({ json: { data } })
  await page.route('**/api/v1/members/me/postings?*', reply({ items: [posting], nextCursor: null }))
  await page.route('**/api/v1/postings/80', reply(posting))
  await page.route('**/api/v1/postings/80/revisions', route => {
    submitted = route.request().postDataJSON()
    return reply({ ...posting, ...submitted })(route)
  })
  await page.goto(new URL('/team/#/postings/new', origin).href)
  const group = page.getByRole('group', { name: '희망 완료일(선택)' })
  await group.getByLabel('희망 완료일(선택) 연도').focus()
  await page.keyboard.type('20270214')
  assert.equal(await group.getByLabel('희망 완료일(선택) 일').inputValue(), '14')
  await group.getByRole('button', { name: /달력 열기/ }).click()
  await page.getByRole('button', { name: '지우기', exact: true }).click()
  assert.ok(await group.evaluate(el => [...el.querySelectorAll('input')].every(i => !i.value && i.checkValidity())))
  await measure(page, group, 'completion-create', 320)

  await page.goto(new URL('/team/#/postings', origin).href)
  await page.getByRole('button', { name: '수정', exact: true }).click()
  const edit = page.getByRole('dialog', { name: '공고 수정', exact: true })
  const fields = edit.getByRole('group', { name: '완료 희망 날짜', exact: true })
  await measure(page, fields, 'completion-edit', 320)
  await fields.getByRole('button', { name: /달력 열기/ }).click()
  const calendar = page.getByRole('dialog', { name: '완료 희망 날짜 선택' })
  assert.equal(await calendar.getByRole('button', { name: '2027년 12월 31일' }).getAttribute('aria-pressed'), 'true')
  await page.keyboard.press('ArrowRight')
  await calendar.getByRole('button', { name: '2028년 1월 1일' }).waitFor()
  await page.keyboard.press('Enter')
  await calendar.waitFor({ state: 'hidden' })
  await edit.getByRole('button', { name: '변경 사항 저장' }).click()
  await edit.waitFor({ state: 'hidden' })
  assert.equal(submitted.desiredCompletionDate, '2028-01-01')
  console.log('TEAM_DATE_PASS draft, create, edit, auto-advance, calendar, leap year, keyboard and 320px')
}

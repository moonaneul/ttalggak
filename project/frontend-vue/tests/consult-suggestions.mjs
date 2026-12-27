import assert from 'node:assert/strict'
import { createHash } from 'node:crypto'
import { mkdir } from 'node:fs/promises'
import { join } from 'node:path'
import { fileURLToPath } from 'node:url'
import { build } from 'vite'
import vue from '@vitejs/plugin-vue'
import { verifyCompletionDate, verifyPostingDates } from './completion-date.mjs'

// Exercise /team/ with the actual DraftView, ConsultationAnswer and CONSULT result shapes.
const sha = text => createHash('sha256').update(text, 'utf8').digest('hex')
const saved = [
  ['q-feature', '고객이 예약을 직접 취소할 수 있어야 하나요?', '네 그랬으면 좋겠어요'],
  ['q-budget', '개발 예산이 정해졌나요, 협의 예정인가요?', '얼마정도 드나요 이정도 만들려면?'],
  ['q-delivery_date', '희망 완료일이 정해졌나요, 협의 예정인가요?', '3달 내에 되었으면 좋겠어요'],
].map(([questionId, questionText, answerText]) => ({ aiRunId: '901', questionId, questionText, answerText }))
const source = answer => 'answer-' + sha(answer.aiRunId + ':' + answer.questionId)
const legacy = saved.map((answer, index) => ({
  item_id: 'old-' + index, item_key: 'scope_' + index, kind: 'FEATURE', state: index ? 'UNDECIDED' : 'KNOWN',
  title: answer.answerText, text: answer.answerText, source_ids: [source(answer)],
}))
const suggestions = [
  { item_id: 'cost', item_key: 'budget', kind: 'CONDITION', state: 'UNDECIDED', source_ids: [source(saved[1])],
    title: '예상 비용 문의', text: '개발 비용은 아직 정하지 않았으며 예상 견적을 문의합니다.' },
  { item_id: 'cancel', item_key: 'cancellation', kind: 'FEATURE', state: 'KNOWN', source_ids: [source(saved[0])],
    title: '고객이 예약을 직접 취소', text: '고객이 예약을 직접 취소할 수 있어야 합니다.' },
  { item_id: 'schedule', item_key: 'delivery_date', kind: 'CONDITION', state: 'KNOWN', source_ids: [source(saved[2])],
    title: '희망 개발 기간', text: '3개월 이내에 개발을 마치길 희망합니다.' },
  { item_id: 'menu', item_key: 'menu', kind: 'FEATURE', state: 'KNOWN', source_ids: ['draft-31-brief'],
    title: '메뉴 사진을 보여 주세요.', text: '메뉴 사진을 보여 주세요.' },
]
const job = aiRunId => ({ aiRunId, task: 'CONSULT', status: 'SUCCEEDED', schemaVersion: 'java-ai-handoff-v3.0.0' })
const list = items => ({ items, nextCursor: null })
const policy = { version: 'consult-dev-v1', content: '의뢰 내용과 저장한 답변을 분석합니다.' }

async function measure(page, panel, name, width) {
  await page.setViewportSize({ width, height: width < 600 ? 844 : 980 })
  await page.evaluate(() => document.fonts.ready)
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), name + ' overflow at ' + width)
  if (process.env.UI_CAPTURES && !process.env.UI_NO_SHOTS && [320, 390, 1440].includes(width)) {
    await mkdir(process.env.UI_CAPTURES, { recursive: true })
    await panel.evaluate(el => el.scrollIntoView({ block: 'start' }))
    await panel.screenshot({ path: join(process.env.UI_CAPTURES, name + '-' + width + '.png'), animations: 'disabled' })
  }
}

// A correct DOM value can still leave the last line below the visible input.
async function assertItemFits(field, text) {
  const metrics = await field.evaluate(async el => {
    await document.fonts.ready
    // Let the viewport change, ResizeObserver and the following layout settle.
    await new Promise(done => requestAnimationFrame(() => requestAnimationFrame(() => requestAnimationFrame(done))))
    const css = getComputedStyle(el)
    return {
      width: innerWidth, text: el.value, rows: el.rows, height: el.clientHeight, content: el.scrollHeight,
      minimum: Math.floor(2 * parseFloat(css.lineHeight) + parseFloat(css.paddingTop) + parseFloat(css.paddingBottom)),
      visible: el.scrollTop === 0 && el.clientWidth > 0 && el.scrollWidth <= el.clientWidth,
    }
  })
  assert.equal(metrics.text, text)
  assert.equal(metrics.rows, 2)
  assert.ok(metrics.height >= metrics.minimum && metrics.visible, `항목의 기본 크기와 시작 위치 (${metrics.width}px)`)
  assert.ok(metrics.content <= metrics.height, `항목 끝이 가려집니다 (${metrics.width}px, ${metrics.content} > ${metrics.height})`)
  return metrics.height
}

// Exercise labels that do not occur in the current forms without changing the product or its data.
async function verifyRequestText(browser) {
  const cases = [
    ['항목 이름', '항목 이름을'], ['항목 내용', '항목 내용을'], ['추가 정보', '추가 정보를'],
    ['사유', '사유를'], ['연락처 2', '‘연락처 2’에 들어갈 내용을'], ['API', '‘API’에 들어갈 내용을'],
    ['어떤 작업이 필요한가요?', '‘어떤 작업이 필요한가요?’에 대한 답변을'],
  ]
  const entry = 'virtual:request-text'
  const fixture = [
    "import { createApp, h } from 'vue'",
    "import RequestText from '/src/team/RequestText.vue'",
    "createApp({ render: () => window.labels.map((label, i) => h(RequestText, {",
    "  label, limit: 4, rows: i % 2 ? 2 : undefined, required: true, modelValue: ''",
    "})) }).mount(document.body)",
  ].join('\n')
  const { output } = await build({
    root: fileURLToPath(new URL('../', import.meta.url)), configFile: false, logLevel: 'error',
    plugins: [vue(), { name: 'fixture', resolveId: id => id === entry ? id : null, load: id => id === entry ? fixture : null }],
    build: { write: false, rollupOptions: { input: entry } },
  })
  const page = await browser.newPage()
  try {
    await page.evaluate(labels => { window.labels = labels }, cases.map(([label]) => label))
    await page.addScriptTag({ content: output.find(file => file.type === 'chunk' && file.isEntry).code })
    assert.equal(await page.getByRole('alert').count(), 0)
    for (const [label, target] of cases) {
      const input = page.getByLabel(label, { exact: true })
      for (const [text, message] of [
        ['', target + ' 입력해 주세요.'], ['   ', target + ' 입력해 주세요.'],
        ['가😀끝', ''], ['가😀끝!', target + ' 4자 이내로 줄여 주세요. 현재 5자예요.'], ['정상', ''],
      ]) {
        await input.fill(text)
        assert.equal(await input.evaluate(el => el.checkValidity()), !message)
        assert.equal(await input.inputValue(), text)
        assert.equal(await input.evaluate(el => el.validationMessage), message)
        assert.equal(await input.getAttribute('aria-invalid'), String(!!message))
        const id = await input.getAttribute('aria-describedby')
        if (message) assert.equal(await page.locator('#' + id).innerText(), message)
        else assert.equal(id, null)
      }
    }
  } finally { await page.close() }
}

export async function verifyConsultSuggestions(page, origin) {
  await verifyRequestText(page.context().browser())
  const draft = {
    draftId: '31', title: '식당 예약 웹사이트', brief: '테이블 예약과 취소가 필요합니다. 메뉴 사진을 보여 주세요.',
    items: [], editable: true, archived: false, rowVersion: 7, scopeHash: sha('draft-31-v7'),
    budgetMode: 'NEGOTIABLE', budgetAmountWon: null, deadlineMode: 'NEGOTIABLE', desiredCompletionDate: null,
    consultationAnswers: [...saved].reverse(), // Evidence must match by source, not by display order.
  }
  const writes = []
  let extraResult
  await page.route('**/api/v1/**', async route => {
    const request = route.request()
    const path = new URL(request.url()).pathname.slice('/api/v1'.length)
    const ok = data => route.fulfill({ json: { data } })
    if (request.method() === 'GET') {
      if (path === '/members/me/postings' || path === '/members/me/applications') return ok(list([]))
      if (path === '/postings/78') return ok({
        postingId: '78', postingRevisionId: '79', title: draft.title, brief: draft.brief, items: draft.items,
        status: 'OPEN', ownerNickname: '합성 의뢰인', recruitDeadline: '2099-01-01T00:00:00Z',
        budgetMode: draft.budgetMode, deadlineMode: draft.deadlineMode, budgetAmountWon: null, desiredCompletionDate: null,
      })
      if (path === '/drafts/31/consultations' && extraResult) return ok(list([job('904')]))
      if (path === '/ai-runs/904') return ok({ ...job('904'), error: null, result: extraResult })
      if (path === '/drafts') return ok(list([{ draftId: draft.draftId, title: draft.title, rowVersion: draft.rowVersion,
        featureCount: 0, conditionCount: 0, archived: false, editable: true }]))
      if (path === '/drafts/31') return ok(draft)
      if (path === '/members/me/invitations' || path === '/drafts/31/documents') return ok(list([]))
      if (path === '/ai-consultation-policy') return ok({ ...policy, sha256: sha(policy.content), developmentDraft: true })
      if (path === '/drafts/31/consultations') return ok(list([job(draft.items.length ? '903' : '902')]))
      if (path === '/ai-runs/902' || path === '/ai-runs/903') {
        if (draft.items.length) return ok({ ...job('903'), status: 'STALE', result: null, error: null })
        const id = path.split('/').pop()
        return ok({ ...job(id), error: null, result: { suggested_items: id === '902' ? legacy : suggestions,
          excluded_item_keys: [], questions: [], unresolved_topics: [] } })
      }
      return route.fallback()
    }
    writes.push([path, request.postDataJSON()])
    if (request.method() === 'PATCH' && path === '/drafts/31') {
      const { expectedVersion, ...input } = request.postDataJSON()
      assert.equal(expectedVersion, draft.rowVersion)
      Object.assign(draft, input, { rowVersion: draft.rowVersion + 1, consultationAnswers: [] })
      return ok(draft)
    }
    if (path === '/drafts/31/consultations') return ok({ ...job('903'), status: 'PENDING' })
    if (path === '/drafts/31/consultation-answers') {
      const { aiRunId, answers } = request.postDataJSON()
      draft.consultationAnswers = answers.map(a => ({
        ...a, aiRunId, questionText: extraResult.questions.find(q => q.question_id === a.questionId).question,
      }))
      draft.rowVersion++
      extraResult = undefined
      return ok(draft)
    }
    if (path !== '/drafts/31/consultation-results/apply') return route.fulfill({ status: 400 })
    const { selectedItems } = request.postDataJSON()
    draft.items = selectedItems.map(({ itemId, audience }, index) => {
      const { item_key, title, text, state, kind } = (extraResult?.suggested_items ?? suggestions)
        .find(item => item.item_id === itemId)
      return { itemId: String(index + 1), itemKey: item_key, audience, title, text, state, kind }
    })
    draft.rowVersion++
    extraResult = undefined
    draft.scopeHash = sha('draft-31-v8')
    return ok({ draft, appliedItems: selectedItems.map(({ itemId }, i) => ({ sourceItemId: itemId, draftItemId: draft.items[i].itemId })) })
  })

  await page.goto(new URL('/team/#/intake', origin).href)
  await page.getByRole('button', { name: draft.title + ' 열기' }).click()
  const panel = page.getByRole('group', { name: '의뢰 상담' })
  const cards = panel.locator('.consult-item')
  const apply = panel.getByRole('button', { name: '선택 항목만 초안에 반영' })
  const reconsult = panel.getByRole('button', { name: '다시 상담하기', exact: true })
  await cards.nth(2).waitFor()
  assert.equal(await panel.locator('.consult-item[data-legacy=true]').count(), 3)
  assert.equal(await cards.locator('input:enabled,select:enabled').count(), 0)
  assert.ok(!await apply.count() || await apply.isDisabled())
  assert.match(await cards.first().innerText(), /다시 상담/)
  assert.equal(await reconsult.isDisabled(), true)
  assert.deepEqual(writes, [])
  await cards.first().locator('summary').click()
  assert.ok((await cards.first().innerText()).includes(saved[0].questionText))
  assert.ok((await cards.first().innerText()).includes(saved[0].answerText))
  assert.doesNotMatch(await panel.textContent(), /answer-[a-f0-9]{64}/)
  await measure(page, panel, 'consult-legacy', 390)
  await panel.getByRole('checkbox', { name: /이번 AI 상담에 동의/ }).check()
  await reconsult.click()
  await cards.nth(3).waitFor()
  assert.equal(await cards.locator('input:checked').count(), 0)
  assert.ok(await apply.isDisabled())
  assert.equal(await cards.locator('select').count(), 2)
  for (const index of [0, 2]) assert.equal(await cards.nth(index).locator('select').count(), 0)
  assert.match(await cards.first().innerText(), /미정/)
  assert.match(await cards.first().innerText(), /희망 예산/)
  assert.match(await cards.nth(1).innerText(), /요청 기능/)
  assert.match(await cards.nth(2).innerText(), /의뢰 조건/)
  assert.doesNotMatch(await cards.nth(1).innerText(), /정해짐/)
  for (const [index, item] of suggestions.entries()) {
    const card = cards.nth(index)
    assert.equal((await card.innerText()).split(item.text).length - 1, 1, 'Show each description only once')
    assert.ok((await card.innerText()).includes(item.title))
  }
  for (const width of [320, 360, 390, 768, 844, 1024, 1440]) await measure(page, panel, 'consult-proposals', width)
  for (const [index, answer] of [saved[1], saved[0], saved[2]].entries()) {
    const card = cards.nth(index)
    await card.locator('details > summary').click()
    await card.getByText(answer.answerText, { exact: false }).last().waitFor()
    assert.ok((await card.innerText()).includes(answer.questionText))
    for (const other of saved) if (other !== answer) assert.ok(!(await card.innerText()).includes(other.answerText))
  }
  await cards.nth(3).locator('summary').click()
  assert.ok((await cards.nth(3).innerText()).includes(draft.brief))
  assert.doesNotMatch(await panel.textContent(), /answer-[a-f0-9]{64}|draft-31-brief/)
  for (const width of [1440, 390]) await measure(page, panel, 'consult-evidence', width)
  for (const index of [0, 1, 2]) await cards.nth(index).getByRole('checkbox').check()
  await cards.nth(1).getByRole('combobox').selectOption('CUSTOMER')
  await apply.click()
  await page.getByRole('group', { name: '의뢰 항목 3' }).waitFor()
  assert.deepEqual(writes, [
    ['/drafts/31/consultations', { expectedVersion: 7, allowAiUse: true, consentVersion: 'consult-dev-v1' }],
    ['/drafts/31/consultation-results/apply', { expectedDraftVersion: 7, aiRunId: '903', selectedItems: [
      { itemId: 'cost', audience: 'COMMON' }, { itemId: 'cancel', audience: 'CUSTOMER' }, { itemId: 'schedule', audience: 'COMMON' },
    ] }],
  ])
  assert.deepEqual(await page.getByLabel('항목 이름', { exact: true }).evaluateAll(inputs => inputs.map(input => input.value)),
    suggestions.slice(0, 3).map(item => item.title))
  assert.equal(await page.getByRole('group', { name: '의뢰 항목 1' }).getByLabel('범위 상태').inputValue(), 'UNDECIDED')
  await panel.getByText(/이전 결과는 사용할 수 없어요/).waitFor()
  await page.reload()
  await page.getByRole('button', { name: draft.title + ' 열기' }).click()
  await panel.getByText(/이전 결과는 사용할 수 없어요/).waitFor()
  assert.equal(await apply.count(), 0)
  assert.ok(await page.getByRole('button', { name: '의뢰 초안 저장' }).isDisabled())
  for (const [index, item] of draft.items.entries()) {
    const row = page.getByRole('group', { name: '의뢰 항목 ' + (index + 1) })
    assert.equal(await row.getByLabel('항목 내용').inputValue(), item.text)
    assert.equal(await row.getByLabel('이용 대상').count(), item.kind === 'CONDITION' ? 0 : 1)
    if (item.kind === 'FEATURE') assert.equal(await row.getByLabel('이용 대상').inputValue(), 'CUSTOMER')
  }
  for (const width of [320, 390, 1440]) await measure(page, page.locator('.draft-body'), 'consult-saved', width)

  // Identical replies in different runs, an unrelated answer source, and old raw period cards.
  const repeated = { ...saved[0], aiRunId: '897', questionId: 'q-review', questionText: '후기 사진을 등록할 수 있어야 하나요?' }
  draft.consultationAnswers.push(repeated)
  const oldForms = ['세 달', '삼 개월', '3개월', '3달', '두 달 안에', '한 달 정도', '최대 2개월', '다음 달까지',
    '일정 협의 가능', '네 그렇게 해 주세요', '아니요', 'q-budget', 'ba19dcd0-1023-4b54-ba70-23456789abcd']
  extraResult = {
    suggested_items: [
      { ...suggestions[1], title: '후기 사진 등록', text: '후기 사진을 등록합니다.', source_ids: [source(repeated)] },
      { ...suggestions[0], source_ids: [source({ ...saved[1], aiRunId: '896' })] },
      { ...suggestions[2], state: 'EXCLUDED', title: '외부 결제', text: '외부 결제는 제외합니다.', item_key: 'payment', kind: 'FEATURE' },
      { ...suggestions[3], title: '예약 취소', text: '3일 이내에 예약 취소를 허용합니다.' },
      { ...suggestions[3], item_id: 'copy', title: draft.brief, text: draft.brief },
      ...oldForms.map((title, index) => ({ ...suggestions[2], item_id: 'period-' + index, title })),
    ],
    questions: [
      { question_id: 'q-scope', question: '어떤 기능이 필요하세요?', reason: '짧은 답변만으로는 범위를 정하기 어려워요.' },
      { question_id: 'q-recommendation_match', question: '어떤 특징의 게임을 추천하면 좋을까요?', reason: '입력 문구 → 원하는 특징처럼 적어 주세요.' },
      { question_id: 'q-recommendation_catalog', question: '추천할 게임을 어디에서 찾을까요?', reason: '‘직접 등록한 목록’, ‘제공한 파일’, ‘외부 서비스’ 중에서 골라 주세요.' },
      { question_id: 'q-game', question: "어떤 게임의 느낌을 원하시는지, 예를 들어 '아이템을 수집하고 스킬을 키우는 심플한 RPG'나",
        reason: '현재 의뢰에서 함께 정할 내용입니다.' },
      { question_id: 'q-access', question: '수정할 수 있는 사람을 알려 주세요.', reason: '권한을 확인해야 합니다.' },
      { question_id: 'q-quote', question: '알림은 ‘문자로 보낼까요?', reason: '열린 인용 부호' },
      { question_id: 'q-particle', question: '받을 자료는 예를 들어 사진이나?', reason: '끊긴 예시' },
      { question_id: 'q-bad', question: '직접 결제하거나?', reason: '이전 질문' },
    ],
  }
  await page.reload()
  await page.getByRole('button', { name: draft.title + ' 열기' }).click()
  await cards.first().locator('summary').click()
  assert.ok((await cards.first().innerText()).includes(repeated.questionText))
  assert.ok(!(await cards.first().innerText()).includes(saved[0].questionText))
  assert.match(await cards.nth(1).innerText(), /근거 원문을 확인할 수 없어/)
  assert.ok(await cards.nth(1).getByRole('checkbox').isDisabled())
  assert.match(await cards.nth(2).innerText(), /제외 조건/)
  assert.ok(await cards.nth(2).getByRole('checkbox').isDisabled())
  assert.ok(await cards.nth(3).getByRole('checkbox').isEnabled())
  const copied = cards.nth(4)
  assert.equal(await copied.getByRole('checkbox').count(), 0)
  assert.match(await copied.innerText(), /원문을 그대로 옮긴 항목/)
  await copied.locator('summary').click()
  assert.ok((await copied.innerText()).includes(draft.brief), 'Preserve the source for manual review')
  assert.equal(await panel.locator('.consult-item[data-legacy=true]').count(), oldForms.length + 1)
  assert.doesNotMatch(await panel.textContent(), /q-budget|ba19dcd0|answer-[a-f0-9]{64}/)
  await cards.first().getByRole('checkbox').check()
  assert.ok(await apply.isEnabled())
  const scope = panel.getByRole('textbox', { name: /어떤 기능이 필요하세요\?/ })
  await scope.fill('추가 답변을 작성하고 있습니다.')
  assert.ok(await apply.isDisabled())
  assert.ok(await page.getByLabel('의뢰 제목', { exact: true }).isDisabled())
  page.once('dialog', dialog => dialog.dismiss())
  await page.getByRole('button', { name: '새 의뢰 작성' }).click()
  assert.equal(await scope.inputValue(), '추가 답변을 작성하고 있습니다.')
  await scope.fill('')
  assert.ok(await apply.isEnabled())
  const game = panel.getByRole('textbox', { name: /^어떤 게임의 느낌을 원하시나요\?/ })
  assert.doesNotMatch(await panel.innerText(), /심플한 RPG|원하시는지, 예를 들어/)
  assert.ok(await game.isEditable())
  assert.ok(await panel.getByRole('textbox', {name: /수정할 수 있는 사람을 알려 주세요\./}).isEditable())
  assert.equal(await panel.getByText(/이전 질문이 중간에 끊겼어요/).count(), 3)
  assert.doesNotMatch(await panel.innerText(), /사진이나\?|알림은 ‘문자로/)
  assert.equal(await panel.getByRole('textbox').count(), 5)
  const criterion = panel.getByRole('textbox', { name: /^어떤 특징의 게임을/ })
  const separator = panel.getByRole('button', { name: /입력 뒤에 화살표/ })
  assert.ok(await separator.isDisabled())
  await criterion.fill('주말에 쉬고 싶어')
  await separator.click()
  await page.keyboard.insertText('짧은 퍼즐')
  assert.equal(await criterion.inputValue(), '주말에 쉬고 싶어 → 짧은 퍼즐')
  assert.ok(await separator.isDisabled())
  await criterion.fill('')
  const catalog = panel.getByRole('textbox', { name: /^추천할 게임을 어디에서/ })
  const file = panel.getByRole('button', { name: '제공한 파일', exact: true })
  assert.equal(await catalog.inputValue(), '')
  await file.click()
  assert.equal(await catalog.inputValue(), '제공한 파일')
  assert.ok(await apply.isDisabled())
  await file.click()
  assert.equal(await catalog.inputValue(), '')
  await catalog.fill('관리자가 등록한 목록만')
  assert.ok(await file.isDisabled())
  await catalog.fill('')
  assert.doesNotMatch(await panel.innerText(), /직접 결제하거나\?|현재 의뢰에서 함께 정할 내용입니다/)
  await measure(page, panel.locator('form').first(), 'consult-questions', 320)
  await game.fill('차분한 분위기의 게임을 원해요.')
  assert.ok(await panel.getByRole('button', { name: '답변 저장' }).isEnabled())
  assert.ok(await apply.isDisabled())
  await game.fill('')
  assert.ok(await apply.isEnabled())
  assert.equal(writes.length, 2)

  await verifyCompletionDate(page, measure)
  assert.equal(writes.length, 2, 'An invalid date must not be submitted')
  // The first item is undecided. Its body may be empty, unlike the next confirmed item.
  for (const [name, limit, required, index = 0] of [
    ['의뢰 제목', 160, true], ['의뢰 내용', 4000, true], ['항목 이름', 160, true],
    ['항목 내용', 2000, false], ['항목 내용', 2000, true, 1],
  ]) {
    const input = page.getByLabel(name, { exact: true }).nth(index)
    assert.equal(await input.evaluate(field => field.required), required)
    const savedValue = await input.inputValue()
    for (const size of [limit - 1, limit, limit + 1]) {
      const raw = '한'.repeat(size - 1) + '끝'
      await input.fill(raw)
      assert.equal(await input.inputValue(), raw, name + ' 원문이 자동으로 잘리면 안 됩니다.')
      assert.equal(await input.evaluate(field => field.validity.valid), size <= limit)
    }
    await page.getByRole('button', { name: '의뢰 초안 저장' }).click()
    const alert = page.getByRole('alert').filter({ hasText: name })
    assert.match(await alert.innerText(), new RegExp(limit + '자 이내로 줄여'))
    assert.equal(await alert.innerText(), name + '을 ' + limit + '자 이내로 줄여 주세요. 현재 ' + (limit + 1) + '자예요.')
    assert.equal(writes.length, 2, name + ' 초과 시 서버 요청 금지')
    await input.fill('')
    if (required) {
      await page.getByRole('button', { name: '의뢰 초안 저장' }).click()
      assert.equal(await alert.innerText(), name + '을 입력해 주세요.')
      assert.equal(writes.length, 2, name + ' 필수값 누락 시 서버 요청 금지')
    } else {
      assert.ok(await input.evaluate(field => field.validity.valid))
      assert.equal(await alert.count(), 0)
    }
    await input.fill(savedValue)
    assert.ok(await input.evaluate(field => field.validity.valid))
    assert.equal(await alert.count(), 0)
  }
  console.log('TEAM_REQUEST_TEXT_PASS label grammar, UTF-16 limits, required and optional inputs, accessible recovery')
  await page.getByRole('button', { name: '의뢰 초안 저장' }).click()
  await page.getByText('의뢰 초안을 저장했어요.').waitFor()
  assert.equal(writes.length, 3)
  assert.equal(writes[2][0], '/drafts/31')
  assert.equal(writes[2][1].deadlineMode, 'DATE')
  assert.equal(writes[2][1].desiredCompletionDate, '2027-02-14')

  await page.goto(new URL('/team/#/postings/78?from=recruitment', origin).href)
  const posting = page.locator('.posting-overview')
  await posting.getByRole('button', { name: '지원하기', exact: true }).waitFor()
  const publicText = await posting.innerText()
  for (const item of draft.items) assert.ok(publicText.includes(item.text))
  for (const answer of saved) assert.ok(!publicText.includes(answer.answerText))
  assert.match(publicText, /희망 예산/)
  assert.match(publicText, /희망 개발 기간/)
  assert.doesNotMatch(publicText, /이용 대상|공고 #|answer-[a-f0-9]{64}|메뉴 사진을 보여 주세요\.\s*메뉴 사진을 보여 주세요\./)
  assert.equal(await posting.locator('.requirements-grid li').count(), 3)
  for (const width of [320, 390, 1440]) await measure(page, posting, 'consult-posting', width)
  await verifyPostingDates(page, origin, measure)
  const writeCount = writes.length
  draft.brief = '수업 예약은 받고 카드 결제는 제외해 주세요.'
  draft.items = []
  draft.consultationAnswers = []
  const booking = { item_id: 'reserve', item_key: 'reserve', kind: 'FEATURE', state: 'KNOWN',
    title: '수업 예약 접수', text: '손님이 수업을 예약할 수 있습니다.', source_ids: ['draft-31-brief'] }
  const exclusion = { ...booking, item_id: 'exclude-pay', item_key: 'payment', state: 'EXCLUDED',
    title: '카드 결제', text: '이번 작업 범위에서 ‘카드 결제’ 항목을 제외합니다.' }
  extraResult = { questions: [], suggested_items: [booking, exclusion,
    { ...exclusion, item_id: 'bad-source', item_key: 'other', source_ids: ['unknown'] },
    { ...exclusion, item_id: 'copied', item_key: 'copy', title: draft.brief, text: draft.brief },
  ] }
  await page.goto(new URL('/team/#/intake', origin).href)
  const openDraft = () => page.getByRole('button', { name: draft.title + ' 열기' }).click()
  await openDraft()
  const record = panel.getByRole('button', { name: '카드 결제 제외 조건으로 기록' })
  await record.waitFor()
  assert.equal(await panel.getByRole('button', { name: /제외 조건으로 기록/ }).count(), 1)
  const general = cards.nth(1).getByRole('checkbox')
  assert.ok(await general.isDisabled())
  assert.equal(await record.getAttribute('aria-pressed'), 'false')
  assert.ok(await apply.isDisabled())
  await record.press('Space')
  assert.equal(await record.getAttribute('aria-pressed'), 'true')
  assert.ok(await apply.isEnabled())
  assert.ok(await general.isDisabled() && !await general.isChecked())
  await record.click()
  assert.ok(await apply.isDisabled())
  await cards.first().getByRole('checkbox').check()
  assert.equal(await record.getAttribute('aria-pressed'), 'false')
  await record.click()
  assert.equal(writes.length, writeCount)
  for (const width of [320, 390, 1440]) await measure(page, panel, 'consult-exclusion', width)
  const version = draft.rowVersion
  await Promise.all([
    page.waitForResponse(response => response.request().method() === 'POST' &&
      response.url().endsWith('/drafts/31/consultation-results/apply') && response.ok()),
    apply.click(),
  ])
  assert.deepEqual(writes.slice(writeCount), [['/drafts/31/consultation-results/apply', {
    expectedDraftVersion: version, aiRunId: '904',
    selectedItems: [{ itemId: 'reserve', audience: 'COMMON' }, { itemId: 'exclude-pay', audience: 'COMMON' }],
  }]])
  assert.deepEqual(draft.items.map(item => item.state), ['KNOWN', 'EXCLUDED'])
  const savedRow = page.getByRole('group', { name: '의뢰 항목 2', exact: true })
  const storedState = savedRow.getByRole('combobox', { name: '범위 상태', exact: true })
  assert.equal(await storedState.inputValue(), 'EXCLUDED')
  // Neither a matching item key nor a matching item ID can be recorded as a new exclusion.
  extraResult = { questions: [], suggested_items: [exclusion, { ...exclusion, item_key: 'other-key', item_id: draft.items[1].itemId }] }
  await page.reload()
  await openDraft()
  await cards.nth(1).waitFor()
  assert.equal(await storedState.inputValue(), 'EXCLUDED')
  assert.equal(await savedRow.getByLabel('항목 내용', { exact: true }).inputValue(), exclusion.text)
  assert.equal(await panel.getByRole('button', { name: /제외 조건으로 기록/ }).count(), 0)
  assert.equal(await panel.locator('.consult-item input:enabled').count(), 0)
  assert.equal(writes.length, writeCount + 1)

  // FR-27-AC02. Reproduce the cropped second description seen after applying the two suggestions.
  draft.title = '게임 추천 챗봇'
  draft.brief = '기분을 입력하면 게임을 추천하고 게임 이름과 추천 이유를 알려 주세요.'
  draft.items = []
  const result = '챗봇은 게임 이름과 추천 이유를 표시합니다. 추천한 게임의 어떤 특징이 사용자가 입력한 기분과 맞는지 설명합니다.'
  extraResult = { questions: [], suggested_items: [
    { ...booking, item_id: 'game', item_key: 'game', title: '기분에 맞는 게임 추천',
      text: '사용자가 채팅창에 기분을 입력해 보내면 챗봇은 그에 맞는 게임을 골라 답변합니다.' },
    { ...booking, item_id: 'results', item_key: 'results', kind: 'CONDITION', title: '게임 이름과 추천 이유 표시', text: result },
  ] }
  await page.setViewportSize({ width: 375, height: 844 })
  await page.reload()
  await openDraft()
  for (const index of [0, 1]) await cards.nth(index).getByRole('checkbox').check()
  await apply.click()
  const bodies = page.getByRole('textbox', { name: '항목 내용', exact: true })
  await assertItemFits(bodies.nth(1), result)
  await page.reload()
  await openDraft()
  const second = bodies.nth(1)
  await assertItemFits(second, result)
  const short = '이름을 표시합니다.'
  const long = result + '\n\n' + '추가 설명입니다. '.repeat(20) + '마지막 줄입니다.'
  await second.fill(short)
  const minimum = await assertItemFits(second, short)
  await second.fill(long)
  assert.ok(await assertItemFits(second, long) > minimum)
  assert.ok(await second.evaluate(el => el === document.activeElement))
  await second.fill(short)
  assert.equal(await assertItemFits(second, short), minimum)
  await second.fill(long)
  await page.getByRole('button', { name: '이 항목 제거' }).first().click()
  await assertItemFits(bodies.first(), long)
  await page.getByRole('button', { name: '의뢰 초안 저장' }).click()
  await page.getByText('의뢰 초안을 저장했어요.').waitFor()
  assert.deepEqual(writes.at(-1)[1].items.map(item => [item.itemKey, item.text]), [['results', long]])
  await page.reload()
  await openDraft()
  const heights = []
  for (const width of [320, 375, 1440, 320]) {
    await page.setViewportSize({ width, height: 844 })
    heights.push(await assertItemFits(bodies.first(), long))
    assert.equal(await bodies.count(), 1)
  }
  assert.ok(heights[0] > heights[2])
  assert.equal(heights[0], heights[3])
  console.log('TEAM_ITEM_HEIGHT_PASS applied, edited, removed and reopened at 320, 375 and 1440px', heights)

  // FR-27. A pasted exclusion after the limit must survive editing and must never be silently omitted.
  extraResult = { suggested_items: [], questions: [
    { question_id: 'q-scope', question: '어떤 기능이 필요하세요?', reason: '제외할 기능도 적어 주세요.' },
    { question_id: 'q-budget', question: '예산은 정하셨나요?', reason: '모르면 비워 두셔도 됩니다.' },
  ] }
  await page.reload()
  await openDraft()
  const saveAnswers = panel.getByRole('button', { name: '답변 저장', exact: true })
  const budget = panel.getByRole('textbox', { name: /^예산은 정하셨나요/ })
  const previous = writes.length
  const answerVersion = draft.rowVersion
  await scope.waitFor()
  assert.ok(await saveAnswers.isDisabled())
  assert.equal(await scope.getAttribute('maxlength'), null)
  assert.equal(await budget.evaluate(el => el.required), false)
  const tail = '😀 예약 취소는 제외합니다.'
  const corrected = '한'.repeat(2000 - tail.length) + tail
  const oversized = '가' + corrected
  assert.equal([...oversized].length, 2000)
  assert.equal(oversized.length, 2001)
  // Dispatch the paste and insert all text in one browser edit without touching the system clipboard.
  await scope.focus()
  const insert = await scope.evaluate((el, text) => {
    const clipboardData = new DataTransfer()
    clipboardData.setData('text/plain', text)
    return el.dispatchEvent(new ClipboardEvent('paste', { clipboardData, bubbles: true, cancelable: true }))
  }, oversized)
  if (insert) await page.keyboard.insertText(oversized)
  await assertItemFits(scope, oversized)
  assert.equal(await scope.getAttribute('aria-invalid'), 'true')
  const hint = await scope.getAttribute('aria-describedby')
  assert.ok(hint)
  const warning = page.locator('#' + hint)
  assert.equal(await warning.getAttribute('role'), 'alert')
  assert.match(await warning.innerText(), /2000자 이내로 줄여 주세요\. 현재 2001자/)
  assert.equal(await scope.evaluate(el => el.validity.valid), false)
  await budget.fill('협의')
  assert.ok(await saveAnswers.isDisabled())
  const attemptSave = () => scope.evaluate(el => el.form.dispatchEvent(new Event('submit', { bubbles: true, cancelable: true })))
  await attemptSave()
  assert.equal(await scope.inputValue(), oversized)
  await scope.fill(corrected.slice(1))
  assert.equal(await scope.getAttribute('aria-invalid'), 'false')
  assert.equal(await scope.getAttribute('aria-describedby'), null)
  assert.ok(await saveAnswers.isEnabled())
  // Vue's v-model intentionally lags a Korean IME composition. Do not submit the previous valid text.
  await scope.focus()
  await scope.evaluate(el => {
    el.dispatchEvent(new CompositionEvent('compositionstart', { bubbles: true }))
    el.setRangeText('가나', 0, 0, 'end')
    el.dispatchEvent(new InputEvent('input', { bubbles: true, isComposing: true, data: '가나' }))
  })
  assert.ok(await saveAnswers.isDisabled())
  await attemptSave()
  await scope.evaluate(el => el.dispatchEvent(new CompositionEvent('compositionend', { bubbles: true, data: '가나' })))
  assert.equal(await scope.getAttribute('aria-invalid'), 'true')
  assert.ok(await saveAnswers.isDisabled())
  assert.equal(writes.length, previous)
  await budget.fill('')
  await scope.fill(corrected)
  await assertItemFits(scope, corrected)
  assert.ok(await scope.evaluate(el => el.validity.valid))
  assert.equal(await warning.count(), 0)
  assert.ok(await saveAnswers.isEnabled())
  await saveAnswers.click()
  await page.getByText(/답변을 저장했어요\. 다시 상담하면/).waitFor()
  assert.deepEqual(writes.slice(previous), [['/drafts/31/consultation-answers', {
    expectedDraftVersion: answerVersion, aiRunId: '904', answers: [{ questionId: 'q-scope', answerText: corrected }],
  }]])
  await page.reload()
  await openDraft()
  await panel.getByText('저장한 답변 보기', { exact: true }).click()
  assert.equal(await panel.locator('.consult-history dd').innerText(), corrected)
  console.log('TEAM_CONSULT_ANSWER_PASS paste, UTF-16, IME, blocked submission, restored exclusion and optional answer')
  console.log('TEAM_CONSULT_PASS mock saved answers, legacy review, evidence, audience, explicit draft selection')
}

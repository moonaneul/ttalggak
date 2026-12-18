// In-memory browser transport checks without a web server, credentials or real tokens.
import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
import ts from 'typescript'

const storage = new Map()
globalThis.sessionStorage = {
  getItem: key => storage.get(key), setItem: (key, value) => storage.set(key, value),
  removeItem: key => storage.delete(key),
}
globalThis.BroadcastChannel = undefined
const source = await readFile(new URL('../src/team/session-api-client.ts', import.meta.url), 'utf8')
const js = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2022 } }).outputText
const clientUrl = 'data:text/javascript;base64,' + Buffer.from(js).toString('base64')
const client = await import(clientUrl)
const policySource = await readFile(new URL('../src/team/policy-api.ts', import.meta.url), 'utf8')
const policyJs = ts.transpileModule(policySource, { compilerOptions: { module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2022 } }).outputText
const policyUrl = 'data:text/javascript;base64,' + Buffer.from(policyJs.replace('./session-api-client', clientUrl)).toString('base64')
const policy = await import(policyUrl)
for (const [entryRoute, mySide, to] of [
  ['DIRECT_INVITATION', 'CLIENT', '/intake?box=sent'],
  ['DIRECT_INVITATION', 'DEVELOPER', '/intake?box=received'],
  ['POSTING', 'CLIENT', '/recruitment?tab=mine'],
  ['POSTING', 'DEVELOPER', '/recruitment?tab=applied'],
]) assert.equal(policy.negotiationLink({ entryRoute, mySide }).to, to)
const linksSource = await readFile(new URL('../src/team/dashboard-links.ts', import.meta.url), 'utf8')
const linksJs = ts.transpileModule(linksSource, { compilerOptions: { module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2022 } }).outputText
const links = await import('data:text/javascript;base64,' + Buffer.from(linksJs.replace('./policy-api', policyUrl)).toString('base64'))
const allowedTask = { canAct: true, code: 'CONFIRM_RECEIPT', targetType: 'SETTLEMENT', targetId: '61' }
const workspaceTask = { workspaceId: '40', phase: 'REVIEW_ACCEPTED' }
assert.deepEqual(links.taskRoute(workspaceTask, allowedTask),
  { name: 'projects', query: { workspace: '40', section: 'settlement' } })
assert.equal(links.taskRoute(workspaceTask, { ...allowedTask, canAct: false }), undefined)
assert.equal(links.taskRoute(workspaceTask, { ...allowedTask, targetId: '../63' }), undefined)
const contractReview = { ...allowedTask, code: 'REVIEW_CONTRACT', targetType: 'PROPOSAL' }
for (const [route, name] of [['DIRECT_INVITATION', 'initial-contract'], ['POSTING', 'selected-contract']]) {
  const project = { workspaceId: '40', phase: 'NEGOTIATING', contractEntry: { route, sourceId: '12' } }
  const to = { name, params: { id: '12' }, query: { workspace: '40', proposal: '61' } }
  assert.deepEqual(links.taskRoute(project, contractReview), to)
  assert.deepEqual(links.projectLink({ ...project, nextAction: contractReview }).to, to)
  assert.deepEqual(links.projectLink({ ...project, nextAction: { ...contractReview, canAct: false } }).to,
    { name, params: { id: '12' }, query: { workspace: '40' } })
  assert.equal(links.projectLink({ ...project, archived: true }), undefined)
}
assert.deepEqual(links.taskRoute({ workspaceId: '40', phase: 'NEGOTIATING' }, contractReview),
  { name: 'my-projects', query: { phase: 'NEGOTIATING' } })
for (const archived of [true, false]) {
  assert.deepEqual(links.projectLink({ workspaceId: '40', phase: 'NEGOTIATION_CLOSED', archived }).to,
    { name: 'project-history', params: { workspaceId: '40' } })
}
for (const [targetType, name, key] of [
  ['DIRECT_INVITATION', 'intake', 'invitation'],
  ['SUPPORT_INVITATION', 'support-requests', 'request'],
  ['SELECTION_OFFER', 'applications', 'offer'],
]) assert.deepEqual(links.taskRoute({ workspaceId: null }, { ...allowedTask, targetType }), { name, query: { [key]: '61' } })
for (const [scopeKind, targetType, mySide, to] of [
  ['DIRECT_INVITATION', 'DIRECT_INVITATION', 'CLIENT', { name: 'intake', query: { box: 'sent', invitation: '61' } }],
  ['SUPPORT_INVITATION', 'SUPPORT_INVITATION', 'CLIENT', { name: 'support-requests', query: { box: 'sent', request: '61' } }],
  ['SELECTION_OFFER', 'SELECTION_OFFER', 'CLIENT', { name: 'posting-applicants', query: { offer: '61' } }],
  ['APPLICATION', 'POSTING', 'DEVELOPER', { name: 'applications', query: { application: '49' } }],
]) {
  const group = { scopeKind, scopeId: '49', mySide, workspaceId: null }
  const waiting = { ...allowedTask, targetType, canAct: false }
  assert.deepEqual(links.waitingTaskRoute(group, waiting), to)
  assert.equal(links.waitingTaskRoute(group, { ...waiting, targetId: '../61' }), undefined)
}
assert.deepEqual(links.waitingTaskRoute(workspaceTask, { ...allowedTask, canAct: false }),
  { name: 'projects', query: { workspace: '40', section: 'settlement' } })
assert.deepEqual(links.waitingTaskRoute({
  workspaceId: '40', phase: 'NEGOTIATING', contractEntry: { route: 'POSTING', sourceId: '12' },
}, { ...contractReview, canAct: false }), {
  name: 'selected-contract', params: { id: '12' }, query: { workspace: '40', proposal: '61' },
})
for (const [targetType, query] of [
  ['PROPOSAL', { proposal: '61' }],
  ['WORK_REQUEST', { request: '61' }],
  ['INSPECTION', { inspection: '61' }],
  ['INSPECTION_HELP', { section: 'review', help: '61' }],
  ['DELIVERY', { section: 'delivery' }],
]) assert.deepEqual(links.workspaceActionRoute('40', { ...allowedTask, targetType }),
  { name: 'projects', query: { workspace: '40', ...query } })
const selectionSource = await readFile(new URL('../src/team/initial-contract-selection.ts', import.meta.url), 'utf8')
const selectionJs = ts.transpileModule(selectionSource, { compilerOptions: { module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2022 } }).outputText
const { planInitialSelection } = await import('data:text/javascript;base64,' + Buffer.from(selectionJs).toString('base64'))
const selectedApplication = { postingRevisionId: '11', quoteAmountWon: 1000000, durationDays: 10,
  answers: [{ itemId: '1', state: 'INCLUDED', text: '메뉴 포함' }, { itemId: '2', state: 'UNANSWERED', text: '' }] }
const selectedDraft = { totalAmountWon: 1200000, durationDays: 12, items: [
  { requirementId: '21', postingItemId: '1', replyId: null, title: '메뉴', text: '메뉴 화면', scopeType: 'INCLUDED' },
  { requirementId: '22', postingItemId: '2', replyId: '30', title: '예약', text: '30분 간격', scopeType: 'INCLUDED' },
] }
const postingBasis = { postingRevisionId: '11', items: [{ itemId: '1', state: 'KNOWN', title: '메뉴', text: '메뉴 화면' },
  { itemId: '2', state: 'UNDECIDED', title: '예약', text: '' }] }
const thread = (itemId, replyId, additionalAmountWon, additionalDays, proposedTerm) => ({
  itemId, threadId: '40' + replyId, rowVersion: 2, basisCurrent: true, status: 'ANSWERED',
  latestReply: { replyId, additionalAmountWon, additionalDays, proposedTerm },
})
const latestReplies = [thread('2', '31', 300000, 3, '15분 간격'), thread('1', '32', 100000, 1, '메뉴 다국어 표시')]
const staleChoice = planInitialSelection(selectedApplication, selectedDraft, latestReplies, { '21': '', '22': '30' }, postingBasis)
assert.equal(staleChoice.valid, false)
assert.equal(staleChoice.rows[1].invalid, true)
const replacement = planInitialSelection(selectedApplication, selectedDraft, latestReplies, { '21': '32', '22': '31' }, postingBasis)
assert.equal(replacement.valid, true)
assert.equal(replacement.amountWon, 1400000)
assert.equal(replacement.durationDays, 14)
assert.equal(replacement.rows[1].afterText, '15분 간격')
assert.deepEqual(replacement.selections.map(row => row.replyId), ['32', '31'])
const cleared = planInitialSelection(selectedApplication, selectedDraft, latestReplies, { '21': '', '22': '' }, postingBasis)
assert.equal(cleared.amountWon, 1000000)
assert.equal(cleared.durationDays, 10)
assert.equal(cleared.rows[1].afterScope, 'DEFERRED')
assert.equal(cleared.rows[1].afterText, '예약 (조건 미정)')
const wrongItem = planInitialSelection(selectedApplication, selectedDraft, latestReplies, { '21': '31', '22': '' }, postingBasis)
assert.equal(wrongItem.valid, false)
const excessive = planInitialSelection(selectedApplication, selectedDraft, [thread('2', '33', 999999999999999, 1, '범위 초과')], { '21': '', '22': '33' }, postingBasis)
assert.equal(excessive.overLimit, true)
assert.equal(excessive.amountWon, null)
const snapshotSource = await readFile(new URL('../src/team/contract-types.ts', import.meta.url), 'utf8')
const snapshotJs = ts.transpileModule(snapshotSource, { compilerOptions: { module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2022 } }).outputText
const snapshotUrl = 'data:text/javascript;base64,' + Buffer.from(snapshotJs).toString('base64')
const snapshot = await import(snapshotUrl)
const wireContract = { snapshotHash: 'server-hash', contract: {
  items: [{ requirementId: 48, name: '예약' }], criteria: [{ id: 120, requirementId: 48, isRequired: true }],
} }
const contractView = snapshot.normalizeContractIds(wireContract)
assert.equal(contractView.contract.criteria[0].id, '120')
assert.equal(contractView.contract.items[0].requirementId, '48')
assert.equal(contractView.contract.criteria[0].requirementId, '48')
assert.equal(contractView.snapshotHash, 'server-hash')
assert.equal(wireContract.contract.criteria[0].id, 120)
assert.equal(contractView.sourceContract.criteria[0].id, 120)
assert.deepEqual(snapshot.normalizeContractIds(contractView), contractView)
assert.throws(() => snapshot.normalizeContractIds({ contract: { items: [{ requirementId: Number.MAX_SAFE_INTEGER + 1 }], criteria: [] } }))
const changeSource = await readFile(new URL('../src/team/change-api.ts', import.meta.url), 'utf8')
const changeJs = ts.transpileModule(changeSource, { compilerOptions: { module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2022 } }).outputText
const change = await import('data:text/javascript;base64,' + Buffer.from(changeJs.replaceAll('./session-api-client', clientUrl).replaceAll('./contract-types', snapshotUrl)).toString('base64'))
const historyEvent = { eventId: 'opaque', occurredAt: '2026-12-17T04:00:00Z', sequenceNo: 2 }
for (const [kind, version] of [['CONTRACT_CONFIRMED', 1], ['CHANGE_CONFIRMED', 2]]) {
  assert.deepEqual(links.historyRecordLink('40', { ...historyEvent, kind, sequenceNo: version }), {
    to: { name: 'contract-copy', params: { workspaceId: '40', version } }, text: `확정 계약 v${version} 사본 보기`,
  })
}
for (const kind of ['INSPECTION_STARTED', 'CORRECTION_REQUESTED', 'INSPECTION_ACCEPTED']) {
  const event = { ...historyEvent, kind, inspectionId: '59' }
  assert.deepEqual(links.historyRecordLink('40', event), {
    to: { name: 'projects', query: { workspace: '40', inspection: '59' } }, text: '이 검수 기록 보기',
  })
  assert.equal(links.historyRecordLink('40', { ...historyEvent, kind }), undefined)
  assert.equal(links.historyRecordLink('40', { ...event, inspectionId: '../59' }), undefined)
}
assert.equal(links.historyRecordLink('40', { ...historyEvent, kind: 'REDELIVERED', inspectionId: '59' }), undefined)
assert.equal(links.historyRecordLink('40', { ...historyEvent, kind: 'CHANGE_CONFIRMED', sequenceNo: 0 }), undefined)
assert.equal(links.historyRecordLink('../40', { ...historyEvent, kind: 'CHANGE_CONFIRMED' }), undefined)
const documentSource = await readFile(new URL('../src/team/document-api.ts', import.meta.url), 'utf8')
const documentJs = ts.transpileModule(documentSource, { compilerOptions: { module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2022 } }).outputText
const attachments = await import('data:text/javascript;base64,' + Buffer.from(documentJs.replace('./session-api-client', clientUrl)).toString('base64'))
const referenceSource = await readFile(new URL('../src/team/reference-api.ts', import.meta.url), 'utf8')
const referenceJs = ts.transpileModule(referenceSource, { compilerOptions: { module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2022 } }).outputText
const reference = await import('data:text/javascript;base64,' + Buffer.from(referenceJs.replace('./session-api-client', clientUrl)).toString('base64'))
const referenceItem = { referenceProjectId: 'REF:24', recordKind: 'HISTORICAL_REFERENCE', budgetAmountWon: '9007199254740993' }
const reportSource = await readFile(new URL('../src/team/report-api.ts', import.meta.url), 'utf8')
const reportJs = ts.transpileModule(reportSource, { compilerOptions: { module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2022 } }).outputText
const reports = await import('data:text/javascript;base64,' + Buffer.from(reportJs.replace('./session-api-client', clientUrl)).toString('base64'))
const restrictionSource = await readFile(new URL('../src/team/restriction-api.ts', import.meta.url), 'utf8')
const restrictionJs = ts.transpileModule(restrictionSource, { compilerOptions: { module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2022 } }).outputText
const restrictions = await import('data:text/javascript;base64,' + Buffer.from(restrictionJs.replace('./session-api-client', clientUrl)).toString('base64'))
const postingTarget = { targetKind: 'POSTING', targetId: '30', label: '합성 공고', status: 'ACTIVE', postingStatus: 'OPEN' }
const closureSource = await readFile(new URL('../src/team/early-closure-api.ts', import.meta.url), 'utf8')
const closureJs = ts.transpileModule(closureSource, { compilerOptions: { module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2022 } }).outputText
const closure = await import('data:text/javascript;base64,' + Buffer.from(closureJs.replace('./session-api-client', clientUrl)).toString('base64'))
const closureTerms = { reason: '일정 변경', remainingIssues: '', issueAgreement: '', paymentAgreement: '잔액 지급 합의' }
const closingProposal = { id: '80', status: 'PENDING', snapshotHash: 'a'.repeat(64) }
let archived = false
const member = { memberId: '14', loginId: 'demo', nickname: 'test', accountType: 'USER', status: 'ACTIVE' }
const history = []
let cookie = true
globalThis.fetch = async (url, init) => {
  const path = url.slice('/api/v1'.length)
  const headers = new Headers(init.headers)
  history.push(path)
  const ok = data => Response.json({ data })
  if (path === '/reports' || path === '/admin/reports/62/resolve') {
    const intake = path === '/reports'
    assert.equal(init.method, 'POST')
    assert.equal(headers.get('Idempotency-Key'), intake ? 'report-30' : 'resolve-62')
    if (cookie) assert.equal(headers.get('X-CSRF-TOKEN'), 'csrf')
    else assert.equal(headers.get('Authorization'), 'Bearer synthetic')
    assert.deepEqual(JSON.parse(init.body), intake
      ? { targetKind: 'POSTING', targetId: '30', expectedPostingRevisionId: '5', reasonCode: 'SPAM', description: '공고 설명' }
      : { resolution: 'GUIDANCE', reason: '합성 검토' })
    return ok({ reportId: '62', status: intake ? 'RECEIVED' : 'RESOLVED' })
  }
  if (path === '/admin/reports?limit=20&status=RECEIVED&cursor=63') {
    assert.equal(init.method ?? 'GET', 'GET')
    if (!cookie) assert.equal(headers.get('Authorization'), 'Bearer synthetic')
    return ok({ items: [{ reportId: '62', status: 'RECEIVED' }], nextCursor: null })
  }
  if (path === '/admin/restrictions?targetKind=POSTING&targetId=30') {
    assert.equal(init.method ?? 'GET', 'GET')
    if (!cookie) assert.equal(headers.get('Authorization'), 'Bearer synthetic')
    return ok(postingTarget)
  }
  if (path === '/admin/restrictions') {
    assert.equal(init.method, 'POST')
    if (cookie) assert.equal(headers.get('X-CSRF-TOKEN'), 'csrf')
    else assert.equal(headers.get('Authorization'), 'Bearer synthetic')
    const releasing = headers.get('Idempotency-Key') === 'release-30'
    assert.equal(headers.get('Idempotency-Key'), releasing ? 'release-30' : 'restrict-30')
    const next = releasing ? 'ACTIVE' : 'RESTRICTED'
    assert.deepEqual(JSON.parse(init.body), { targetKind: 'POSTING', targetId: '30',
      expectedStatus: releasing ? 'RESTRICTED' : 'ACTIVE', newStatus: next, reason: releasing ? '확인 완료' : '합성 검토' })
    return ok({ target: { ...postingTarget, status: next, postingStatus: 'PAUSED' }, pausedOrExpiredPostingCount: 0 })
  }
  if (path.startsWith('/workspaces/14/early-closure')) {
    if (init.method !== 'POST') {
      assert.equal(path, '/workspaces/14/early-closure?proposalId=80')
      return ok({ phase: 'DEVELOPING', proposal: closingProposal })
    }
    if (cookie) assert.equal(headers.get('X-CSRF-TOKEN'), 'csrf')
    else assert.equal(headers.get('Authorization'), 'Bearer synthetic')
    if (path === '/workspaces/14/early-closure') {
      assert.equal(headers.get('Idempotency-Key'), 'close-proposal')
      assert.deepEqual(JSON.parse(init.body), { ...closureTerms, expectedEpoch: 3, expectedBasisHash: 'b'.repeat(64), confirm: true })
      return ok(closingProposal)
    }
    assert.equal(path, '/workspaces/14/early-closure/80/decision')
    assert.equal(headers.get('Idempotency-Key'), 'close-response')
    assert.deepEqual(JSON.parse(init.body), { decision: 'ACCEPT', snapshotHash: 'a'.repeat(64), confirm: true })
    return ok({ ...closingProposal, status: 'APPROVED' })
  }
  if (path.startsWith('/reference-projects?')) {
    const query = new URL(url, 'http://localhost').searchParams
    assert.equal(init.method ?? 'GET', 'GET')
    assert.equal(headers.has('Authorization'), false)
    assert.equal(headers.has('X-CSRF-TOKEN'), false)
    assert.equal(query.get('q'), '홈페이지 100%')
    assert.equal(query.get('cursor'), '25')
    assert.equal(query.get('limit'), '12')
    return ok({ items: [referenceItem], nextCursor: null })
  }
  if (path === '/reference-projects/REF%3A24') {
    assert.equal(headers.has('Authorization'), false)
    return ok(referenceItem)
  }
  if (path === '/auth-capabilities') return ok({ jwtAvailable: true })
  if (path === '/csrf') return ok({ headerName: 'X-CSRF-TOKEN', token: 'csrf' })
  if (path === '/members/me') return cookie || headers.has('Authorization') ? ok(member)
    : Response.json({ error: { code: 'AUTHENTICATION_REQUIRED' } }, { status: 401 })
  if (path === '/token-sessions/refresh') return ok({ accessToken: 'synthetic', expiresInSeconds: 30 })
  if (path === '/sessions/current?scope=CURRENT') { cookie = false; return ok(true) }
  if (path.startsWith('/members/me/workspaces?')) {
    const query = new URL(url, 'http://localhost').searchParams
    if (query.has('workspaceId')) {
      assert.equal(query.get('archive'), 'ALL')
      assert.equal(query.get('limit'), '1')
      return ok({ items: [{ workspaceId: '14', archived }], nextCursor: null })
    }
    assert.equal(query.get('archive'), archived ? 'ONLY' : 'EXCLUDE')
    assert.equal(query.get('cursor'), archived ? '32' : null)
    assert.equal(query.get('side'), archived ? 'DEVELOPER' : 'ALL')
    assert.equal(query.get('phase'), archived ? 'NEGOTIATING' : 'ALL')
    return ok({ items: [{ workspaceId: '14', archived }], nextCursor: null })
  }
  if (path === '/inspection-help/18?cursor=29') {
    assert.equal(init.method ?? 'GET', 'GET')
    return ok({ helpRequestId: '18', responses: [{ responseId: '30' }], nextCursor: null })
  }
  if (path === '/inspections/8/help-requests' || path === '/inspection-help/18/responses') {
    assert.equal(init.method, 'POST')
    if (cookie) assert.equal(headers.get('X-CSRF-TOKEN'), 'csrf')
    else assert.equal(headers.get('Authorization'), 'Bearer synthetic')
    const asking = path.endsWith('help-requests')
    assert.equal(headers.get('Idempotency-Key'), asking ? 'ask-8' : 'answer-18')
    assert.deepEqual(JSON.parse(init.body), asking
      ? { expectedVersion: 4, expectedEpoch: 11, criterionIds: ['9', '10'] }
      : { expectedVersion: 1, expectedInspectionVersion: 5, expectedEpoch: 11, instructions: '메뉴 열기', evidenceText: '승인 내역' })
    return ok({ helpRequestId: '18', rowVersion: 1, inspectionVersion: 5, stateEpoch: 11, status: asking ? 'OPEN' : 'ANSWERED' })
  }
  if (path === '/developer-profiles/28/feedback?limit=10&cursor=21') {
    return ok({ headline: '웹 개발', bio: '', items: [{ feedbackId: '19', tags: ['CLEAR'], body: '좋아요' }], nextCursor: null })
  }
  if (path === '/developer-profiles/28/feedback/19/report') {
    assert.equal(init.method, 'POST')
    assert.equal(headers.get('Idempotency-Key'), 'profile-report-19')
    assert.deepEqual(JSON.parse(init.body), { reason: 'SPAM' })
    if (cookie) assert.equal(headers.get('X-CSRF-TOKEN'), 'csrf')
    else assert.equal(headers.get('Authorization'), 'Bearer synthetic')
    return ok(true)
  }
  if (path === '/workspaces/14/feedback' || path === '/workspaces/14/feedback/report') {
    if (!cookie) assert.equal(headers.get('Authorization'), 'Bearer synthetic')
    if ((init.method ?? 'GET') === 'GET') return ok({ mine: null, received: null, reported: false })
    assert.equal(init.method, 'POST')
    if (cookie) assert.equal(headers.get('X-CSRF-TOKEN'), 'csrf')
    const reporting = path.endsWith('/report')
    assert.equal(headers.get('Idempotency-Key'), reporting ? 'report-1' : 'submit-1')
    assert.deepEqual(JSON.parse(init.body), reporting ? { reason: 'PRIVACY' } : { body: '명확했어요', tags: ['CLEAR'], confirmProfileSharing: true })
    return ok({ mine: { body: '명확했어요' }, received: null, reported: reporting })
  }
  if (path.startsWith('/workspaces/14/history?')) {
    assert.equal(init.method ?? 'GET', 'GET')
    if (!cookie) assert.equal(headers.get('Authorization'), 'Bearer synthetic')
    const query = new URL(url, 'http://localhost').searchParams
    assert.equal(query.get('limit'), '10')
    if (query.has('cursor')) {
      assert.equal(query.get('cursor'), 'page+/=')
      return ok({ items: [{ kind: 'WORKSPACE_OPENED' }], nextCursor: null })
    }
    return ok({ items: [{ kind: 'CHANGE_CONFIRMED' }], nextCursor: 'page+/=' })
  }
  if (path === '/workspaces/14/negotiation-close') {
    assert.equal(init.method, 'POST')
    assert.equal(headers.get('Idempotency-Key'), 'close-14')
    assert.deepEqual(JSON.parse(init.body), { reason: '조건 재검토', expectedEpoch: 3 })
    if (cookie) assert.equal(headers.get('X-CSRF-TOKEN'), 'csrf')
    else assert.equal(headers.get('Authorization'), 'Bearer synthetic')
    return ok({ workspaceId: '14', phase: 'NEGOTIATION_CLOSED', stateEpoch: 4, postingStatus: 'OPEN' })
  }
  if (path === '/postings/27/reopen') {
    assert.equal(init.method, 'POST')
    assert.equal(headers.get('Idempotency-Key'), 'reopen-27')
    if (cookie) assert.equal(headers.get('X-CSRF-TOKEN'), 'csrf')
    else assert.equal(headers.get('Authorization'), 'Bearer synthetic')
    assert.deepEqual(JSON.parse(init.body), {
      expectedPostingVersion: 6, basePostingRevisionId: '70', recruitDeadline: '2027-01-07T09:00:00.000Z',
    })
    return ok({ postingId: '27', status: 'OPEN', rowVersion: 7 })
  }
  if (path === '/workspaces/14/my-archive') {
    assert.equal(init.method, 'PUT')
    assert.deepEqual(JSON.parse(init.body), { archived: !archived })
    if (cookie) assert.equal(headers.get('X-CSRF-TOKEN'), 'csrf')
    else assert.equal(headers.get('Authorization'), 'Bearer synthetic')
    archived = !archived
    return ok({ workspaceId: '14', archived })
  }
  if (path === '/drafts/9/documents' && init.method === 'POST') {
    assert.equal(headers.get('Content-Type'), null)
    assert.equal(headers.get('Idempotency-Key'), 'document-9')
    if (cookie) assert.equal(headers.get('X-CSRF-TOKEN'), 'csrf')
    else assert.equal(headers.get('Authorization'), 'Bearer synthetic')
    assert.equal(await init.body.get('file').text(), '첨부 파일')
    assert.equal(init.body.get('ownerAiAllowed'), 'true')
    return ok({ documentId: '42' })
  }
  if (path === '/documents/42/grants/14') {
    assert.equal(init.method, 'PUT')
    if (cookie) assert.equal(headers.get('X-CSRF-TOKEN'), 'csrf')
    else assert.equal(headers.get('Authorization'), 'Bearer synthetic')
    assert.deepEqual(JSON.parse(init.body), { shareEnabled: true, aiAllowed: false })
    return ok({ documentId: '42', shareEnabled: true })
  }
  if (path === '/documents/42/content') {
    if (!cookie) assert.equal(headers.get('Authorization'), 'Bearer synthetic')
    return new Response('첨부 파일', { headers: { 'Content-Type': 'text/plain' } })
  }
  if (path === '/documents/43/content') {
    return Response.json({ error: { code: 'RESOURCE_NOT_FOUND' } }, { status: 404 })
  }
  if (path === '/social/links/start' || path === '/members/me/experiences/22') {
    if (cookie) assert.equal(headers.get('X-CSRF-TOKEN'), 'csrf')
    else assert.equal(headers.get('Authorization'), 'Bearer synthetic')
    if (path.endsWith('/22')) {
      assert.equal(headers.get('If-Match'), '"3"')
      assert.equal(headers.get('Idempotency-Key'), 'request-1')
    }
    return ok(true)
  }
  assert.fail(path)
}
for (const mode of ['cookie', 'jwt']) {
  assert.deepEqual(await client.restoreSession(), member)
  assert.deepEqual(await reference.referenceProjects('홈페이지 100%', '25'), { items: [referenceItem], nextCursor: null })
  assert.deepEqual(await reference.referenceProject('REF:24'), referenceItem)
  assert.equal((await reports.reportPosting('30', '5', 'SPAM', '공고 설명', 'report-30')).reportId, '62')
  assert.equal((await reports.adminReports('RECEIVED', '63')).items[0].status, 'RECEIVED')
  assert.equal((await reports.recordReportGuidance('62', '합성 검토', 'resolve-62')).status, 'RESOLVED')
  const target = await restrictions.restrictionTarget('POSTING', '30')
  assert.deepEqual(target, postingTarget)
  const { target: limited } = await restrictions.changeRestriction(target, '합성 검토', 'restrict-30')
  assert.equal(limited.status, 'RESTRICTED')
  const { target: released } = await restrictions.changeRestriction(limited, '확인 완료', 'release-30')
  assert.equal(released.status, 'ACTIVE')
  assert.equal(released.postingStatus, 'PAUSED')
  assert.deepEqual((await closure.earlyClosure('14', '80')).proposal, closingProposal)
  const closureOffer = await closure.proposeClosure('14', { ...closureTerms, expectedEpoch: 3, expectedBasisHash: 'b'.repeat(64) }, 'close-proposal')
  assert.equal((await closure.decideClosure('14', closureOffer, 'ACCEPT', 'close-response')).status, 'APPROVED')
  assert.equal(history.includes('/token-sessions/refresh'), mode === 'jwt')
  assert.equal(await client.mutate('/members/me/experiences/22', 'DELETE', undefined, 'request-1', 3), true)
  assert.equal(await client.mutate('/social/links/start', 'POST', { provider: 'naver' }), true)
  const help = await change.requestInspectionHelp({ inspectionId: '8', rowVersion: 4, stateEpoch: 11 }, ['9', '10'], 'ask-8')
  assert.equal(help.status, 'OPEN')
  assert.equal((await change.replyInspectionHelp(help, '메뉴 열기', '승인 내역', 'answer-18')).status, 'ANSWERED')
  assert.equal((await change.readInspectionHelp('18', '29')).responses[0].responseId, '30')
  assert.equal((await policy.profileFeedback('28', '21')).items[0].feedbackId, '19')
  assert.equal(await policy.reportProfileFeedback('28', '19', 'SPAM', 'profile-report-19'), true)
  assert.equal((await policy.readFeedback('14')).mine, null)
  assert.equal((await policy.submitFeedback('14', { body: '명확했어요', tags: ['CLEAR'], confirmProfileSharing: true }, 'submit-1')).mine.body, '명확했어요')
  assert.equal((await policy.reportFeedback('14', 'PRIVACY', 'report-1')).reported, true)
  const attachment = new File(['첨부 파일'], '요구사항.txt', { type: 'text/plain' })
  assert.equal((await attachments.uploadDocument('draft', '9', attachment, true, 'document-9')).documentId, '42')
  assert.equal((await attachments.shareDocument('42', '14', true)).shareEnabled, true)
  assert.equal(await (await attachments.downloadDocument('42')).text(), '첨부 파일')
  await assert.rejects(attachments.downloadDocument('43'), { status: 404, code: 'RESOURCE_NOT_FOUND' })
  const events = await policy.projectHistory('14')
  assert.equal(events.items[0].kind, 'CHANGE_CONFIRMED')
  assert.equal((await policy.projectHistory('14', events.nextCursor)).items[0].kind, 'WORKSPACE_OPENED')
  assert.equal((await policy.closeNegotiation('14', 3, '조건 재검토', 'close-14')).phase, 'NEGOTIATION_CLOSED')
  assert.deepEqual(await policy.reopenPosting({ postingId: '27', postingRevisionId: '70', rowVersion: 6 },
    '2027-01-07T09:00:00.000Z', 'reopen-27'), { postingId: '27', status: 'OPEN', rowVersion: 7 })
  assert.equal((await policy.myProjects(false)).items[0].archived, false)
  assert.deepEqual(await policy.setProjectArchive('14', true), { workspaceId: '14', archived: true })
  assert.equal((await policy.myProjects(true, '32', 'DEVELOPER', 'NEGOTIATING')).items[0].archived, true)
  assert.equal((await policy.myProject('14')).archived, true)
  assert.equal(await policy.myProject('15'), undefined)
  assert.deepEqual(await policy.setProjectArchive('14', false), { workspaceId: '14', archived: false })
  if (cookie) {
    await client.signOut('CURRENT')
    assert.equal(await client.restoreSession(), null)
    client.beginSocialLogin()
    cookie = true
    assert.deepEqual(await client.restoreSession(), member)
    assert.equal(history.includes('/token-sessions/refresh'), false)
    cookie = false
    client.clearSession()
  }
}
console.log('PASS cookie, OAuth after logout, JWT restore, CSRF, bearer, If-Match, idempotency, archive, restore, negotiation close, filters, role links, inspection help, project history, document upload/download, feedback, reference catalog, initial contract reply replacement, posting reports, trade restrictions and early closure')

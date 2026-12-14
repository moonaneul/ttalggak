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
const policy = await import('data:text/javascript;base64,' + Buffer.from(policyJs.replace('./session-api-client', clientUrl)).toString('base64'))
for (const [entryRoute, mySide, to] of [
  ['DIRECT_INVITATION', 'CLIENT', '/intake?box=sent'],
  ['DIRECT_INVITATION', 'DEVELOPER', '/intake?box=received'],
  ['POSTING', 'CLIENT', '/recruitment?tab=mine'],
  ['POSTING', 'DEVELOPER', '/recruitment?tab=applied'],
]) assert.equal(policy.negotiationLink({ entryRoute, mySide }).to, to)
const changeSource = await readFile(new URL('../src/team/change-api.ts', import.meta.url), 'utf8')
const changeJs = ts.transpileModule(changeSource, { compilerOptions: { module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2022 } }).outputText
const change = await import('data:text/javascript;base64,' + Buffer.from(changeJs.replaceAll('./session-api-client', clientUrl)).toString('base64'))
const documentSource = await readFile(new URL('../src/team/document-api.ts', import.meta.url), 'utf8')
const documentJs = ts.transpileModule(documentSource, { compilerOptions: { module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2022 } }).outputText
const attachments = await import('data:text/javascript;base64,' + Buffer.from(documentJs.replace('./session-api-client', clientUrl)).toString('base64'))
let archived = false
const member = { memberId: '14', loginId: 'demo', nickname: 'test', accountType: 'USER', status: 'ACTIVE' }
const history = []
let cookie = true
globalThis.fetch = async (url, init) => {
  const path = url.slice('/api/v1'.length)
  const headers = new Headers(init.headers)
  history.push(path)
  const ok = data => Response.json({ data })
  if (path === '/auth-capabilities') return ok({ jwtAvailable: true })
  if (path === '/csrf') return ok({ headerName: 'X-CSRF-TOKEN', token: 'csrf' })
  if (path === '/members/me') return cookie || headers.has('Authorization') ? ok(member)
    : Response.json({ error: { code: 'AUTHENTICATION_REQUIRED' } }, { status: 401 })
  if (path === '/token-sessions/refresh') return ok({ accessToken: 'synthetic', expiresInSeconds: 30 })
  if (path === '/sessions/current?scope=CURRENT') { cookie = false; return ok(true) }
  if (path.startsWith('/members/me/workspaces?')) {
    const query = new URL(url, 'http://localhost').searchParams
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
  assert.equal((await policy.myProjects(false)).items[0].archived, false)
  assert.deepEqual(await policy.setProjectArchive('14', true), { workspaceId: '14', archived: true })
  assert.equal((await policy.myProjects(true, '32', 'DEVELOPER', 'NEGOTIATING')).items[0].archived, true)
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
console.log('PASS cookie, OAuth after logout, JWT restore, CSRF, bearer, If-Match, idempotency, archive, restore, negotiation close, filters, role links, inspection help, project history, document upload/download and feedback')

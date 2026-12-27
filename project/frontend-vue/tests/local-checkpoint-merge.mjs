import assert from 'node:assert/strict'
import { createRequire } from 'node:module'
import { fileURLToPath } from 'node:url'
import { createServer } from 'vite'

const require = createRequire(import.meta.url)
const { chromium } = require(process.env.DL_PLAYWRIGHT || 'playwright')
const server = await createServer({ root: fileURLToPath(new URL('../', import.meta.url)), server: { host: '127.0.0.1', port: 0 } })
await server.listen()
let browser
try {
  browser = await chromium.launch({ executablePath: process.env.DL_CHROME, headless: true })
  const origin = server.resolvedUrls.local[0]
  const servedMain = await (await fetch(new URL('/src/team/main.ts', origin))).text()
  assert.ok(servedMain.includes('teamRoutes'), servedMain.slice(0, 300))
  const member = { memberId: '11', loginId: 'synthetic_client', nickname: '합성 의뢰인', status: 'ACTIVE', accountType: 'USER' }
  const errors = [], calls = [], unknown = []
  let signedIn = false
  let listings = []
  const page = await browser.newPage({ viewport: { width: 390, height: 844 } })
  page.setDefaultTimeout(10000)
  page.on('pageerror', error => { errors.push(error.message); console.log('PAGE ERROR', error.message) })
  const project = { workspaceId: '21', title: '합성 프로젝트', mySide: 'CLIENT', phase: 'DEVELOPING', stateEpoch: 1,
    currentRevisionId: '41', archived: false, entryRoute: 'DIRECT_INVITATION', nextAction: null }
  const invitation = { invitationId: '31', senderId: '12', recipientId: '11', status: 'PENDING',
    expiresAt: '2099-12-31T00:00:00Z', snapshotHash: 'synthetic-hash', basisCurrent: true, workspaceId: null,
    senderNickname: '합성 개발자', senderSide: 'DEVELOPER', draftSnapshot: { title: '합성 초대' } }
  await page.route('**/api/v1/**', async route => {
    const request = route.request(), url = new URL(request.url()), path = url.pathname.replace('/api/v1', '')
    calls.push([request.method(), path, url.search])
    const ok = data => route.fulfill({ json: { data } })
    const sample = {postingId:'25', postingRevisionId:'201', status:'OPEN', rowVersion:1, title:'도예 수업', brief:'정원 제한', recruitDeadline:'2099-12-31T00:00:00Z', budgetAmountWon:null, desiredCompletionDate:null,
      items:[{itemId:'1',title:'정원 제한',text:'정원 6명',state:'KNOWN',kind:'FEATURE'}]}
    const applicants = ['35','33'].map((id,i)=>({applicationId:id,applicationRevisionId:id,applicantId:id,applicantNickname:'개발자'+id,
      postingId:'25',postingRevisionId:'201',status:'SUBMITTED',rowVersion:1,quoteAmountWon:i?1200000:750000,durationDays:i?14:9,
      answers:[{itemId:'1',state:i?'INCLUDED':'DISCUSS',text:i?'공고에 적힌 범위대로 구현합니다.':null}]}))
    if (path === '/postings/25') return ok(sample)
    if (path === '/postings/25/applications') return ok({items: applicants,nextCursor:null})
    if (path === '/ai-comparison-policy') return ok({version:'v1',content:'합성 비교'})
    for (const a of applicants) {
      const base = '/applications/'+a.applicationId
      if (path === base) return ok(a)
      if (path === base+'/analyses') return ok({applicationId:a.applicationId, postingRevisionId:'201',applicationRevisionId:a.applicationId,
        applicationVersion:1,basisCurrent:true,job:{status:'SUCCEEDED',result:{findings:[{item_id:'1',status:'NEEDS_CONFIRMATION',explanation:'검토 필요',question:'정원을 제한하나요?'}]}}})
      if (path === base+'/clarifications') return ok({items:[{threadId:'2',itemId:'1',basisCurrent:a.applicationId==='35',status:'ANSWERED',
        latestReply:{answer:'정원 제한은 제외합니다.',proposedTerm:'명단만 포함',additionalAmountWon:0,additionalDays:0}}],nextCursor:null})
    }
    if (path === '/auth-capabilities') return ok({ jwtAvailable: false })
    if (path === '/members/me') return signedIn ? ok(member) : route.fulfill({ status: 401, json: { error: { code: 'AUTHENTICATION_REQUIRED' } } })
    if (path === '/registration-policy') return ok({ status: 'DRAFT', terms: { version: 't1', content: '합성 약관' }, privacy: { version: 'p1', content: '합성 개인정보 안내' } })
    if (path === '/social/status') return ok({ kakaoEnabled: true, naverEnabled: false, testSignupEnabled: false })
    if (path === '/csrf') return ok({ headerName: 'X-CSRF-TOKEN', token: 'synthetic-csrf' })
    if (path === '/postings') {
      assert.equal(url.searchParams.get('status'), 'OPEN')
      return ok({ items: listings, nextCursor: null })
    }
    if (path === '/notifications' && url.searchParams.get('countOnly') === 'true') return ok({ unreadCount: 2 })
    if (path === '/members/me/workspaces') return ok({ items: [project], nextCursor: null })
    if (path === '/members/me/tasks') return ok({ items: [
      { scopeKind: 'WORKSPACE', scopeId: '21', workspaceId: '21', phase: 'DEVELOPING', title: '합성 프로젝트', mySide: 'CLIENT',
        myTasks: [{ code: 'INSPECT', label: '납품 확인', canAct: true }], waitingForOther: [] },
      { scopeKind: 'DIRECT_INVITATION', scopeId: '31', title: '초대 응답 대기', mySide: 'CLIENT',
        myTasks: [], waitingForOther: [{ code: 'WAIT', label: '상대방 수락 대기', canAct: false }] },
      { scopeKind: 'APPLICATION', scopeId: '35', title: '협의 요청', mySide: 'DEVELOPER', myTasks: [{ code: 'ANSWER_CLARIFICATION', label: '의뢰인 질문에 답변하기', canAct: true, targetType: 'APPLICATION', targetId: '35' }], waitingForOther: [] },
      { scopeKind: 'APPLICATION', scopeId: '61', title: '지원서 확인', mySide: 'CLIENT', myTasks: [{ code: 'REVIEW_APPLICATION', label: '지원서 검토하기', canAct: true, targetType: 'POSTING', targetId: '51' }], waitingForOther: [] },
    ], nextCursor: null })
    if (path === '/workspaces/21/history') return ok({ items: [], nextCursor: null })
    if (path === '/members/me/invitations') {
      const outgoing = url.searchParams.get('box') === 'SENT'
      return ok({ items: [{ ...invitation, ...(outgoing ? { senderId: '11', recipientId: '12', draftSnapshot: { title: '합성 초대', brief: '합성 비공개 내용', items: [] } } : {}) }], nextCursor: null })
    }
    if (path === '/invitations/31/accept') {
      assert.equal(request.headers()['x-csrf-token'], 'synthetic-csrf')
      assert.ok(request.headers()['idempotency-key'])
      return ok({ ...invitation, status: 'ACCEPTED', workspaceId: '21', draftSnapshot: { title: '합성 초대', brief: '수락 후 공개 내용', items: [] } })
    }
    if (path === '/members/me/security') return ok({ passwordChangeAvailable: true })
    if (path === '/members/me/withdrawal') return ok({ canWithdraw: true, activeWorkspaces: [] })
    if (path === '/social/links') return ok({ linked: [], pendingProvider: null, confirmationId: null })
    unknown.push(path)
    return route.fulfill({ status: 404, json: { error: { code: 'UNEXPECTED_ROUTE' } } })
  })
  const visit = async hash => { await page.goto(new URL('/team/#' + hash, origin).href) }
  await visit('/')
  await page.locator('.public-home h1').waitFor()
  await page.getByRole('link', { name: '로그인', exact: true }).waitFor()
  await page.getByText('현재 모집 중인 공고가 없어요.', { exact: true }).waitFor()
  listings = [null, 400000, 600000, 1200000, 800000, 950000, null].map((budgetAmountWon, index) => ({
    postingId: String(100 - index), title: '공고 ' + index, status: 'OPEN', budgetAmountWon,
  }))
  const checkHome = async () => {
    const cards = page.locator('.public-home .job-card')
    await cards.first().waitFor()
    assert.deepEqual(await cards.locator('.job-open').allTextContents(), [0,1,2,3,5,4].map(i => '공고 ' + i))
    assert.ok((await cards.first().innerText()).includes('예산 협의'))
    assert.ok((await cards.first().locator('a').getAttribute('href')).includes('recruitment?posting=100'))
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
  }
  await page.reload()
  await checkHome()
  assert.equal(await page.getByRole('heading', { name: '내 작업', exact: true }).count(), 0)
  await visit('/my-work')
  await page.getByRole('heading', { name: '로그인', exact: true }).waitFor()
  assert.equal(new URLSearchParams(page.url().split('?')[1]).get('next'), '/my-work')
  assert.ok(!calls.some(([, path]) => ['/members/me/workspaces', '/members/me/tasks'].includes(path)))
  await visit('/')
  await page.locator('.public-home h1').waitFor()
  await visit('/invitations/received')
  await page.getByRole('heading', { name: '로그인', exact: true }).waitFor()
  assert.ok(new URL(page.url()).hash.startsWith('#/login?next='))
  await page.getByRole('link', { name: '카카오로 로그인', exact: true }).waitFor()
  assert.equal(await page.getByRole('button', { name: '네이버로 로그인', exact: true }).isDisabled(), true)

  signedIn = true
  await page.goto(new URL('/team/#/', origin).href)
  await page.reload()
  await page.locator('.public-home h1').waitFor()
  await page.getByRole('heading', { name: '새로 올라온 공고' }).waitFor()
  await checkHome()
  assert.equal(await page.title(), '딸깍 | 홈')
  assert.ok(!calls.some(([, path]) => ['/members/me/workspaces', '/members/me/tasks'].includes(path)))
  await page.getByRole('link', { name: '내 작업', exact: true }).click()
  await page.getByRole('heading', { name: '내 작업', exact: true }).waitFor()
  assert.equal(new URL(page.url()).hash, '#/my-work')
  await page.getByRole('heading', { name: '내가 할 일', exact: true }).waitFor()
  await page.getByRole('heading', { name: '상대방 응답 대기', exact: true }).waitFor()
  await page.getByText('납품 확인', { exact: true }).waitFor()
  assert.ok((await page.getByRole('link', { name: '의뢰인 질문에 답변하기', exact: true }).getAttribute('href')).includes('/applications?application=35'))
  assert.ok((await page.getByRole('link', { name: '지원서 검토하기', exact: true }).getAttribute('href')).includes('/postings/51/applications?application=61'))
  await page.getByRole('heading', { name: '참여 프로젝트', exact: true }).waitFor()
  await page.getByText('이력과 관리', { exact: true }).click()
  await page.getByRole('button', { name: '진행 이력 보기', exact: true }).click()
  await page.getByText('아직 기록이 없어요.', { exact: true }).waitFor()
  assert.ok(calls.some(([, path]) => path === '/workspaces/21/history'))
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
  await page.locator('.work-menu > summary').filter({ hasText: '개발 업무' }).click()
  await page.getByRole('link', { name: '받은 직접 초대', exact: true }).click()
  await page.getByRole('heading', { name: '받은 직접 초대', exact: true }).waitFor()
  await page.getByText('초대 수락 후 의뢰 내용 공개', { exact: true }).waitFor()
  assert.equal(await page.getByText('합성 비공개 내용', { exact: true }).count(), 0)
  await page.getByRole('button', { name: '초대 수락하고 계약 협의 시작', exact: true }).click()
  await page.getByText('수락 후 공개 내용', { exact: true }).waitFor()
  assert.ok((await page.getByRole('link', { name: '계약 협의 열기', exact: true }).getAttribute('href')).includes('workspace=21'))
  await page.locator('.work-menu > summary').filter({ hasText: '의뢰 업무' }).click()
  await page.getByRole('link', { name: '보낸 초대', exact: true }).click()
  await page.getByRole('heading', { name: '보낸 초대', exact: true }).waitFor()
  await page.getByText('합성 비공개 내용', { exact: true }).waitFor()
  await page.getByRole('link', { name: '회원정보', exact: true }).last().click()
  await page.getByRole('heading', { name: '로그인 관리', exact: true }).waitFor()
  await page.getByRole('button', { name: '모든 기기에서 로그아웃', exact: true }).click()
  await page.getByRole('heading', { name: '모든 기기에서 로그아웃할까요?', exact: true }).waitFor()
  await page.getByRole('dialog').getByRole('button', { name: '취소', exact: true }).click()
  await visit('/admin')
  await page.locator('.public-home h1').waitFor()
  assert.equal(new URL(page.url()).hash, '#/')
  assert.equal(await page.locator('.admin-page').count(), 0)
  await visit('/postings/25/applications')
  await page.getByRole('button', { name:'지원자 비교', exact:true }).click({timeout:8000})
  const panel = page.locator('.comparison')
  await panel.getByText('명단만 포함', {exact:false}).waitFor({timeout:8000})
  assert.equal(await panel.getByText('정원 제한은 제외합니다.').count(),1)
  assert.equal(await panel.getByText('공고에 적힌 범위대로 구현합니다.').count(),0)
  assert.equal(await panel.getByText('이 질문으로 조건 협의').count(),1)
  member.accountType = 'ADMIN'
  await page.goto('about:blank')
  await visit('/admin')
  await page.getByRole('heading', { name: '관리자 홈', exact: true }).waitFor()
  assert.deepEqual(await page.locator('.admin-page a').evaluateAll(links => links.map(a => a.hash)),
    ['#/recruitment', '#/admin/reports', '#/admin/restrictions'])
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
  assert.deepEqual(errors, [])
  assert.deepEqual(unknown, [])
  console.log('PASS checkpoint homepage, task links, project history, role navigation, invitation privacy and acceptance, shared social links, sessions, guest guard and mobile layout')
} finally {
  if (browser) await browser.close()
  await server.close()
}

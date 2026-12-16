import assert from 'node:assert/strict'
import fs from 'node:fs/promises'
import path from 'node:path'
import { createRequire } from 'node:module'
const require = createRequire(import.meta.url)
const { chromium } = require(process.env.DL_PLAYWRIGHT || 'playwright')
const input = process.argv[2]
if (!input) throw new Error('Pass the output directory of policy_test_stack.py.')
const fixture = JSON.parse(await fs.readFile(path.join(input, 'ready.json'), 'utf8'))
assert.equal(fixture.source, 'SYNTHETIC_ONLY')
assert.equal(new URL(fixture.origin).hostname, '127.0.0.1')
const output = process.argv[3] || path.join(input, 'browser-results')
await fs.mkdir(output, { recursive: true })
const cases = [], errors = []
const browser = await chromium.launch({ executablePath: process.env.DL_CHROME, headless: true })
const password = 'Synthetic-ui-only-password!'
async function check(name, test) { const start = Date.now(); try { await test(); cases.push({ name, status: 'PASS', milliseconds: Date.now() - start }); process.stdout.write('PASS ' + name + '\n') } catch (error) { cases.push({ name, status: 'FAIL', message: error.message }); throw error } }
async function context(extra = {}) { return browser.newContext({ viewport: { width: 1440, height: 1000 }, timezoneId: 'Asia/Seoul', ...extra }) }
function track(page) { page.on('pageerror', error => errors.push(error.message)) }
async function visit(page, route) { await page.goto(fixture.origin + '/team/#' + route); await page.waitForLoadState('networkidle') }
async function submitLogin(page, user) {
  await page.getByLabel('아이디', { exact: true }).fill(user.loginId)
  await page.getByLabel('비밀번호', { exact: true }).fill(password)
  await page.getByRole('button', { name: '로그인', exact: true }).click()
}
async function login(page, user) {
  await visit(page, '/login')
  await submitLogin(page, user)
  await page.waitForURL(url => url.hash === '#/home')
  await page.getByRole('heading', { name: /님의 작업/ }).waitFor()
}
async function nav(page, label) { await page.getByRole('navigation', { name: '주요 메뉴' }).getByRole('link', { name: label, exact: true }).click() }
async function text(page, value) { await page.getByText(value, { exact: false }).first().waitFor() }
async function client(page, paths) { return page.evaluate(async paths => { const { request } = await import('/src/team/session-api-client.ts'); return Promise.all(paths.map(p => request(p))) }, paths) }
async function signedOutHome(page) {
  await page.waitForURL(url => url.hash === '#/')
  const nav = page.getByRole('navigation', { name: '주요 메뉴' })
  await nav.getByRole('link', { name: '로그인', exact: true }).waitFor()
  await nav.getByRole('link', { name: '공고 탐색', exact: true }).waitFor()
  assert.equal(await nav.getByRole('link', { name: '회원정보', exact: true }).count(), 0)
  assert.equal(await page.getByRole('heading', { name: /님의 작업/ }).count(), 0)
}
async function logout(page, scope) {
  await page.getByRole('button', { name: '로그아웃', exact: true }).click()
  const dialog = page.getByRole('dialog', { name: '로그아웃 범위 선택' })
  assert.equal(await dialog.getByRole('button', { name: '선택한 범위에서 로그아웃' }).isEnabled(), false)
  await dialog.getByLabel(scope === 'ALL' ? '모든 로그인에서' : '이 로그인에서만', { exact: false }).check()
  await dialog.getByRole('button', { name: '선택한 범위에서 로그아웃' }).click()
  await signedOutHome(page)
  await page.getByText('로그아웃했습니다.', { exact: true }).waitFor()
}
async function freshFixtures() {
  const suffix = Date.now().toString(36).slice(-7), temporary = []
  async function user(label) {
    const ctx = await context(); temporary.push(ctx); let csrf
    const api = async (method, route, body) => {
      if (method !== 'GET' && !csrf) csrf = (await (await ctx.request.get(fixture.origin + '/api/v1/csrf')).json()).data.token
      const response = await ctx.request.fetch(fixture.origin + '/api/v1' + route, { method, data: body, headers: { 'Content-Type': 'application/json', ...(csrf ? { 'X-CSRF-TOKEN': csrf } : {}), 'Idempotency-Key': crypto.randomUUID() } })
      const envelope = await response.json(); assert(response.ok(), route + ': ' + JSON.stringify(envelope)); return envelope.data
    }
    const policy = await api('GET','/registration-policy')
    const loginId = 'e2e_' + label + '_' + suffix
    const member = await api('POST','/members',{ loginId, nickname: '검증_' + label + '_' + suffix, password, termsVersion: policy.terms.version, privacyVersion: policy.privacy.version })
    await api('POST','/sessions',{loginId,password}); csrf = undefined
    return { api, member: { loginId, memberId: member.memberId, nickname: member.nickname } }
  }
  try {
    const owner = await user('o'), dev = await user('d'), empty = await user('e')
    const policy = await dev.api('GET','/developer-profile-policy')
    await dev.api('PUT','/members/me/profile',{ headline:'합성 개발자',bio:'통합 화면용 합성 소개',field:'WEB',skills:[],matchingOptIn:true,isPublic:true,availableForNewWork:true,expectedRowVersion:0,consentVersion:policy.version })
    const deadline = new Date(Date.now()+172800000).toISOString()
    const posting = async label => {
      const draft = await owner.api('POST','/drafts',{ title:'화면검증_'+label+'_'+suffix,brief:'합성 입력으로 검증하는 메뉴 안내 작업',items:[{kind:'FEATURE',audience:'COMMON',title:'메뉴 안내',text:'메뉴와 가격을 표시합니다.',state:'KNOWN'}],budgetMode:'NEGOTIABLE',budgetAmountWon:null,deadlineMode:'NEGOTIABLE',desiredCompletionDate:null })
      return owner.api('POST','/postings',{ draftId:draft.draftId,expectedDraftVersion:draft.rowVersion,recruitDeadline:deadline,confirmPublicContent:true })
    }
    const apply = row => dev.api('POST','/postings/'+row.postingId+'/applications',{postingRevisionId:row.postingRevisionId,invitationId:null,quoteAmountWon:3000000,durationDays:21,availableStartDate:null,answers:[{itemId:row.items[0].itemId,state:'INCLUDED',text:'메뉴 화면을 구현합니다.'}],workPlan:'합성 메뉴 안내 화면 개발',additionalCosts:'합성 거래이며 실제 청구 없음'})
    const deleted = await posting('삭제'), cancel = await posting('취소'), edit = await posting('수정'), contract = await posting('계약')
    await apply(cancel); const app = await apply(contract)
    const offer = await owner.api('POST','/postings/'+contract.postingId+'/selection-offers',{applicationId:app.applicationId,postingRevisionId:contract.postingRevisionId,applicationRevisionId:app.applicationRevisionId,expectedApplicationVersion:app.rowVersion,expectedPostingVersion:contract.rowVersion,expiresAt:deadline})
    await dev.api('POST','/selection-offers/'+offer.offerId+'/accept',{postingRevisionId:contract.postingRevisionId,applicationRevisionId:app.applicationRevisionId,expectedApplicationVersion:app.rowVersion})
    await owner.api('POST','/postings/'+cancel.postingId+'/revisions',{expectedPostingVersion:cancel.rowVersion,basePostingRevisionId:cancel.postingRevisionId,title:cancel.title,brief:cancel.brief,items:cancel.items.map(({itemId,...item})=>item),budgetMode:'AMOUNT',budgetAmountWon:4200000,deadlineMode:'NEGOTIABLE',desiredCompletionDate:null})
    Object.assign(fixture.users,{ owner:owner.member,developer:dev.member,empty:empty.member }); fixture.postings = {delete:deleted,cancel,edit,contract}
  } finally { for (const ctx of temporary) await ctx.close() }
}
let page, ownerContext, developerContext, emptyContext
try {
  await freshFixtures()
  ownerContext = await context(); page = await ownerContext.newPage(); track(page)
  await check('로그인 필요 화면 접근 차단 및 로그인 후 회원정보 복귀', async () => {
    await visit(page, '/account')
    await page.getByRole('heading', { name: '내 작업을 이어가세요' }).waitFor()
    assert.equal(new URLSearchParams(new URL(page.url()).hash.split('?')[1]).get('next'), '/account')
    await submitLogin(page, fixture.users.owner)
    await page.waitForURL(url => url.hash === '#/account')
    await page.getByRole('heading', { name: '회원정보', exact: true }).waitFor()
    await nav(page, '내 작업')
    await page.getByRole('heading', { name: /님의 작업/ }).waitFor()
  })
  await check('새로고침 후 로그인 복원과 브라우저 저장소 토큰 미보관', async () => { await page.reload(); await page.getByRole('heading', { name: /님의 작업/ }).waitFor(); const storage = await page.evaluate(() => JSON.stringify({ ...localStorage, ...sessionStorage })); assert(!storage.includes('accessToken')); assert(!storage.includes('Bearer')); assert(!storage.includes('DL_REFRESH')) })
  await check('닉네임 변경 응답 유실 후 동일 요청 재시도', async () => {
    await nav(page, '회원정보'); await page.getByLabel('닉네임', { exact: true }).waitFor(); const value = '화면닉_' + Date.now().toString(36); await page.getByLabel('닉네임', { exact: true }).fill(value)
    const keys = []; let aborted = false
    const handler = async route => { if (route.request().method() !== 'PUT') return route.continue(); keys.push(route.request().headers()['idempotency-key']); if (!aborted) { aborted = true; await route.fetch(); await route.abort('failed') } else await route.continue() }
    await page.route('**/api/v1/members/me', handler)
    await page.getByRole('button', { name: '닉네임 저장', exact: true }).click(); await page.getByRole('alert').first().waitFor(); assert.equal(await page.getByLabel('닉네임', { exact: true }).inputValue(), value)
    await page.getByRole('button', { name: '닉네임 저장', exact: true }).click(); await text(page, '닉네임을 변경했습니다.'); await page.unroute('**/api/v1/members/me', handler); assert.equal(keys.length, 2); assert.equal(keys[0], keys[1]); await text(page, value + '님')
  })
  await check('프로필 저장과 수정 불가 아이디 표시', async () => { assert.equal(await page.getByLabel('로그인 아이디', { exact: true }).getAttribute('readonly'), ''); await page.getByLabel('한 줄 소개', { exact: true }).fill('합성 화면에서 저장한 개발자 소개'); await page.getByLabel('소개', { exact: true }).fill('실제 개인정보가 없는 통합 검증 문구'); await page.getByLabel('프로필 공개', { exact: true }).check(); await page.getByRole('button', { name: '프로필 저장', exact: true }).click(); await text(page, '프로필을 저장했습니다.'); await page.reload(); await page.getByLabel('한 줄 소개', { exact: true }).waitFor(); assert.equal(await page.getByLabel('한 줄 소개', { exact: true }).inputValue(), '합성 화면에서 저장한 개발자 소개') })
  await check('진행 계약이 있는 탈퇴 요청 접수 및 계정 유지', async () => { await page.getByRole('button', { name: '탈퇴 절차 확인', exact: true }).click(); const dialog = page.getByRole('dialog', { name: '진행 중인 계약이 있어요' }); await dialog.getByLabel('처리 내용을 확인했습니다.', { exact: true }).check(); await dialog.getByRole('button', { name: '탈퇴 요청 접수', exact: true }).click(); await text(page, '탈퇴 요청을 접수했습니다.'); const [me] = await client(page, ['/members/me']); assert.equal(me.memberId, fixture.users.owner.memberId); await page.reload(); await text(page, '탈퇴 요청 접수:') })
  await page.screenshot({ path: path.join(output, 'account-desktop.png'), fullPage: true })
  await check('모바일 배치와 가로 넘침 없음', async () => { await page.setViewportSize({ width: 390, height: 844 }); assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1)); await page.screenshot({ path: path.join(output, 'account-mobile.png'), fullPage: true }); await page.setViewportSize({ width: 1440, height: 1000 }) })
  await check('지원 없는 공고 삭제 확인과 목록 제외', async () => { await nav(page, '내 공고'); const card = page.locator('article').filter({ has: page.getByRole('heading', { name: fixture.postings.delete.title, exact: true }) }); await card.getByRole('button', { name: '삭제 또는 취소', exact: true }).click(); const dialog = page.getByRole('dialog', { name: '공고 삭제 또는 모집 취소' }); assert.equal(await dialog.getByRole('button', { name: '확인하고 처리하기' }).isEnabled(), false); await dialog.getByLabel('처리 내용을 확인했습니다.', { exact: true }).check(); await dialog.getByRole('button', { name: '확인하고 처리하기' }).click(); await text(page, '공고를 삭제했습니다.'); await page.getByRole('heading', { name: fixture.postings.delete.title, exact: true }).waitFor({ state: 'hidden' }); assert.equal(await page.getByRole('heading', { name: fixture.postings.delete.title, exact: true }).count(), 0) })
  await check('공고 예산 수정 저장', async () => { const card = page.locator('article').filter({ has: page.getByRole('heading', { name: fixture.postings.edit.title, exact: true }) }); await card.getByRole('button', { name: '수정', exact: true }).click(); const dialog = page.getByRole('dialog', { name: '공고 수정', exact: true }); await dialog.getByLabel('예산', { exact: true }).selectOption('AMOUNT'); await dialog.getByLabel('예산 금액(원)', { exact: true }).fill('5500000'); await dialog.getByRole('button', { name: '변경 사항 저장' }).click(); await text(page, '변경 사항을 저장했습니다.'); await card.getByText('5,500,000원', { exact: false }).waitFor() })
  await check('지원 이력 있는 공고를 삭제하면 모집 취소', async () => { const card = page.locator('article').filter({ has: page.getByRole('heading', { name: fixture.postings.cancel.title, exact: true }) }); await card.getByRole('button', { name: '삭제 또는 취소' }).click(); const dialog = page.getByRole('dialog', { name: '공고 삭제 또는 모집 취소' }); await dialog.getByLabel('처리 내용을 확인했습니다.', { exact: true }).check(); await dialog.getByRole('button', { name: '확인하고 처리하기' }).click(); await text(page, '모집을 취소하고 기존 지원 이력을 보존했습니다.'); await card.getByText('모집 취소', { exact: true }).waitFor() })
  await check('AI 없이 직접 공고 작성 및 중복 클릭 차단', async () => { await page.getByRole('link', { name: '새 공고 작성', exact: true }).click(); await page.getByLabel('공고 제목', { exact: true }).fill('직접 작성 통합 검증 공고'); await page.getByLabel('어떤 작업이 필요한가요?', { exact: true }).fill('합성 메뉴 화면을 직접 작성합니다.'); await page.getByLabel('주요 기능 이름', { exact: true }).fill('메뉴 소개'); await page.getByLabel('주요 기능 설명', { exact: true }).fill('메뉴와 가격을 보여주세요.'); await page.getByLabel('모집 마감일', { exact: true }).fill(new Date(Date.now() + 172800000).toISOString().slice(0,16)); await page.getByLabel('입력한 내용을 공개 공고로 게시하는 데 동의합니다.', { exact: true }).check(); let count = 0; const listener = r => { if (new URL(r.url()).pathname === '/api/v1/postings' && r.method() === 'POST') count++ }; page.on('request', listener); await page.getByRole('button', { name: '공고 게시', exact: true }).evaluate(el => { el.click(); el.click() }); await page.getByRole('heading', { name: '직접 작성 통합 검증 공고', exact: true }).waitFor(); page.off('request', listener); assert.equal(count, 1) })
  developerContext = await context(); const dev = await developerContext.newPage(); track(dev)
  await check('지원자의 변경·취소 알림 확인과 읽음 저장', async () => { await login(dev, fixture.users.developer); await nav(dev, '알림'); await dev.getByRole('heading', { name: '지원한 공고의 조건이 변경되었어요' }).waitFor(); await dev.getByRole('heading', { name: '지원한 공고의 모집이 취소되었어요' }).waitFor(); const row = dev.locator('li.notice').filter({ has: dev.getByRole('heading', { name: '지원한 공고의 모집이 취소되었어요' }) }); await row.getByRole('button', { name: '읽음 처리' }).click(); await row.getByText('확인함', { exact: true }).waitFor(); await dev.reload(); await dev.locator('li.notice').filter({ has: dev.getByRole('heading', { name: '지원한 공고의 모집이 취소되었어요' }) }).getByText('확인함', { exact: true }).waitFor(); await dev.screenshot({ path: path.join(output, 'notifications-desktop.png'), fullPage: true }) })
  if (fixture.mode === 'jwt') {
    await check('만료 후 한 탭과 여러 탭의 갱신 직렬화', async () => { const second = await ownerContext.newPage(); track(second); await visit(second, '/account'); await second.getByRole('heading', { name: '회원정보', exact: true }).waitFor(); let refreshes = 0; const listener = r => { if (new URL(r.url()).pathname === '/api/v1/token-sessions/refresh') refreshes++ }; page.on('request', listener); second.on('request', listener); await new Promise(resolve => setTimeout(resolve, fixture.accessSeconds * 1000 + 300)); const [one,two] = await Promise.all([client(page, ['/members/me','/notifications','/members/me/security']),client(second, ['/members/me','/members/me/security'])]); assert.equal(one[0].memberId, fixture.users.owner.memberId); assert.equal(two[0].memberId, fixture.users.owner.memberId); assert.equal(refreshes, 2); page.off('request', listener); second.off('request', listener); await second.close() })
  }
  await check('로그아웃 뒤 지연 응답 차단과 기존 인증 재사용 실패', async () => {
    let release, entered; const ready = new Promise(r => entered = r); const gate = new Promise(r => release = r); let bearer
    const handler = async route => { bearer = route.request().headers()['authorization']; const response = await route.fetch(); entered(); await gate; await route.fulfill({ response }) }
    await page.route('**/api/v1/notifications', handler)
    const pending = client(page, ['/notifications']).catch(e => e.message)
    await ready
    try { await logout(page, 'CURRENT') } finally { release() }
    const result = await pending
    assert(typeof result === 'string' && result.includes('로그인 상태가 변경'))
    await page.unroute('**/api/v1/notifications', handler)
    await signedOutHome(page)
    if (bearer) assert.equal((await ownerContext.request.get(fixture.origin+'/api/v1/members/me',{headers:{Authorization:bearer}})).status(),401)
    await page.reload()
    await signedOutHome(page)
    await visit(page, '/account')
    await page.getByRole('heading', { name: '내 작업을 이어가세요' }).waitFor()
  })
  await check('모든 로그인 로그아웃은 다른 브라우저 세션도 해제', async () => { await login(page, fixture.users.owner); const another = await context(); const other = await another.newPage(); await login(other, fixture.users.owner); await logout(page,'ALL'); await nav(other,'회원정보'); await other.getByRole('heading', { name: '내 작업을 이어가세요' }).waitFor(); await another.close() })
  const signupContext = await context(); const signup = await signupContext.newPage(); track(signup)
  const signupUser = { loginId: 'ui_' + Date.now().toString(36), nickname: '가입화면_' + Date.now().toString(36) }
  await check('회원가입 화면의 동의와 실제 가입', async () => {
    await visit(signup, '/register'); await signup.getByLabel('아이디', {exact:true}).fill(signupUser.loginId); await signup.getByLabel('닉네임', {exact:true}).fill(signupUser.nickname); await signup.getByLabel('비밀번호', {exact:true}).fill(password)
    assert.equal(await signup.getByRole('button',{name:'가입하기',exact:true}).isEnabled(), false)
    await signup.getByLabel('이용약관에 동의합니다.', {exact:true}).check(); await signup.getByLabel('개인정보 안내에 동의합니다.', {exact:true}).check(); await signup.getByRole('button',{name:'가입하기',exact:true}).click(); await signup.getByRole('heading',{name:'내 작업을 이어가세요'}).waitFor(); await login(signup, signupUser)
  })
  await check('비밀번호 변경 화면과 이전 비밀번호 로그인 차단', async () => {
    await nav(signup,'회원정보'); await signup.getByLabel('현재 비밀번호',{exact:true}).fill(password); await signup.getByLabel('새 비밀번호',{exact:true}).fill(password+'Changed'); await signup.getByLabel('새 비밀번호 확인',{exact:true}).fill(password+'Changed'); await signup.getByRole('button',{name:'비밀번호 변경',exact:true}).click(); await signup.getByRole('heading',{name:'내 작업을 이어가세요'}).waitFor()
    await signup.getByLabel('아이디',{exact:true}).fill(signupUser.loginId); await signup.getByLabel('비밀번호',{exact:true}).fill(password); await signup.getByRole('button',{name:'로그인',exact:true}).click(); await signup.getByRole('alert').waitFor(); await signup.getByLabel('비밀번호',{exact:true}).fill(password+'Changed'); await signup.getByRole('button',{name:'로그인',exact:true}).click(); await signup.getByRole('heading',{name:/님의 작업/}).waitFor()
  }); await signupContext.close()
  const socialContext = await context(); const privateSeed = JSON.parse(await fs.readFile(path.join(input,'private-seed.json'),'utf8')); await socialContext.addCookies(privateSeed.socialCookies); const social = await socialContext.newPage(); track(social)
  await check('소셜 전용 계정은 비밀번호 변경 폼 숨김', async () => { await visit(social,'/account'); await text(social,'소셜 로그인 전용 계정'); assert.equal(await social.getByLabel('현재 비밀번호', { exact:true }).count(),0) }); await socialContext.close()
  emptyContext = await context(); const empty = await emptyContext.newPage(); track(empty)
  await check('계약 없는 회원의 실제 탈퇴와 이후 로그인 차단', async () => { await login(empty,fixture.users.empty); await nav(empty,'회원정보'); await empty.getByRole('button',{name:'탈퇴 절차 확인',exact:true}).click(); const dialog=empty.getByRole('dialog',{name:'회원탈퇴 확인'}); await dialog.getByLabel('계속하려면 ‘탈퇴’를 입력해 주세요.',{exact:true}).fill('탈퇴'); await dialog.getByLabel('처리 내용을 확인했습니다.',{exact:true}).check(); await dialog.getByRole('button',{name:'탈퇴 완료하기',exact:true}).click(); await empty.getByRole('heading',{name:'내 작업을 이어가세요'}).waitFor(); await empty.getByLabel('아이디',{exact:true}).fill(fixture.users.empty.loginId); await empty.getByLabel('비밀번호',{exact:true}).fill(password); await empty.getByRole('button',{name:'로그인',exact:true}).click(); await empty.getByRole('alert').waitFor() })
  assert.deepEqual(errors,[])
} catch(error) {
  if(page) await page.screenshot({path:path.join(output,'failure.png'),fullPage:true}).catch(()=>{})
  process.stderr.write(error.stack+'\n');process.exitCode=1
} finally {
  await fs.writeFile(path.join(output,'results.json'),JSON.stringify({mode:fixture.mode,source:'SYNTHETIC_ONLY',cases,pageErrors:errors},null,2));await browser.close()
}

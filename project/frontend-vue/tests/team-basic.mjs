import assert from 'node:assert/strict'
import { captureRelease } from './release-capture.mjs'
import { randomUUID } from 'node:crypto'
import { createRequire } from 'node:module'
import { createServer } from 'vite'

const require = createRequire(import.meta.url)
const { chromium } = require(process.env.DL_PLAYWRIGHT || 'playwright')
const target = new URL(process.argv[2])
assert.equal(target.hostname, '127.0.0.1')
assert.equal(target.protocol, 'http:')
const server = await createServer({
  server: { host: '127.0.0.1', port: 0, proxy: { '/api': { target: target.origin } } },
})
await server.listen()

const password = 'Synthetic-work-a-password!'
const newPassword = 'Synthetic-work-a-new-password!'
const stamp = randomUUID().replaceAll('-', '').slice(0, 9)
const owner = { id: 'owner_' + stamp, nickname: '검증 의뢰인 ' + stamp }
const other = { id: 'guest_' + stamp, nickname: '검증 개발자 ' + stamp }
const title = '공고 검증 ' + stamp
const revisedTitle = title + ' 수정'
let browser

async function register(page, account) {
  await page.goto(new URL('/team/#/signup/local', server.resolvedUrls.local[0]).href)
  await page.getByRole('heading', { name: '회원가입', exact: true }).waitFor()
  await page.getByLabel('아이디').fill(account.id)
  await page.getByLabel('비밀번호', { exact: true }).fill(password)
  await page.getByLabel('닉네임', { exact: true }).fill(account.nickname)
  await page.getByLabel('이용약관에 동의합니다.', { exact: true }).check()
  await page.getByLabel('개인정보 안내에 동의합니다.', { exact: true }).check()
  await page.getByRole('button', { name: '가입하기' }).click()
  await page.getByText('가입했습니다. 로그인해 주세요.', { exact: false }).waitFor()
  await login(page, account.id, password)
}

async function submitLogin(page, id, secret) {
  await page.getByLabel('아이디', { exact: true }).fill(id)
  await page.getByLabel('비밀번호', { exact: true }).fill(secret)
  await page.getByRole('button', { name: '로그인', exact: true }).click()
}

async function login(page, id, secret) {
  await submitLogin(page, id, secret)
  await page.waitForURL(url => url.hash === '#/home')
  await page.getByRole('heading', { name: /님의 작업/ }).waitFor()
  await page.getByRole('navigation', { name: '주요 메뉴' }).getByRole('link', { name: '마이페이지', exact: true }).click()
  await page.getByRole('heading', { name: '마이페이지', exact: true }).waitFor()
}

const home = server.resolvedUrls.local[0]
const go = (page, path) => page.goto(new URL('/team/#' + path, home).href)
const card = (page, title) => page.getByRole('article').filter({
  has: page.getByRole('heading', { name: title, exact: true }),
})
async function openPosting(page, name) {
  await card(page, name).getByRole('button', { name: '공고 보기' }).click()
  await page.getByRole('heading', { name, exact: true }).waitFor()
}

const navLink = (page, name) => page.getByRole('navigation', { name: '주요 메뉴' })
  .getByRole('link', { name, exact: true })
const loginTarget = url => new URLSearchParams(url.hash.slice('#/login?'.length)).get('next')
async function publicHome(page) {
  await page.waitForURL(url => url.hash === '#/')
  await page.getByRole('heading', { level: 1, name: /의뢰부터 검수까지/ }).waitFor()
  await navLink(page, '공고 탐색').waitFor()
  await navLink(page, '로그인').waitFor()
  assert.equal(await navLink(page, '내 작업').count(), 0)
  assert.equal(await page.getByLabel('비밀번호', { exact: true }).count(), 0)
}

async function guestJourney(guest) {
  const forbidden = [], admin = []
  const observeGuest = req => {
    const path = new URL(req.url()).pathname
    if (!path.startsWith('/api/v1/')) return
    // Session discovery may query the current member, but never their private collections.
    if (req.method() === 'GET' && /^\/api\/v1\/(?:auth-capabilities|registration-policy|members\/me|social\/status|csrf|postings(?:\/\d+)?)$/.test(path)) return
    if (req.method() === 'POST' && path === '/api/v1/token-sessions/refresh') return
    forbidden.push(req.method() + ' ' + path)
  }
  guest.on('request', observeGuest)
  guest.on('request', req => {
    const path = new URL(req.url()).pathname
    if (path.startsWith('/api/v1/admin/')) admin.push(path)
  })
  await guest.goto(new URL('/team/', home).href)
  await publicHome(guest)
  await navLink(guest, '로그인').click()
  await guest.getByRole('heading', { name: '내 작업을 이어가세요' }).waitFor()
  await navLink(guest, '딸깍 홈').click()
  await publicHome(guest)
  await guest.reload()
  await publicHome(guest)
  await navLink(guest, '공고 탐색').click()
  await guest.getByLabel('공고 제목 검색').fill('예약 관리 범위를 함께')
  assert.equal(await guest.getByText(revisedTitle, { exact: true }).count(), 0)
  await guest.getByRole('button', { name: '본문·요구사항까지 검색' }).click()
  await guest.getByText(revisedTitle, { exact: true }).first().waitFor()
  await guest.getByText(/본문·요구사항 포함 .+건/).waitFor()
  assert.ok(await guest.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1))
  await guest.getByLabel('공고 제목 검색').fill(revisedTitle)
  await openPosting(guest, revisedTitle)
  await guest.waitForURL(url => /^#\/postings\/\d+\?from=recruitment$/.test(url.hash))
  const detail = new URL(guest.url()).hash.slice(1)
  const path = detail.split('?')[0]
  const prompt = guest.getByRole('link', { name: '로그인하고 지원하기', exact: true })
  await prompt.waitFor()
  await guest.reload()
  await prompt.waitFor()
  await guest.getByText('메뉴와 예약 관리 범위를 함께 확인합니다.', { exact: true }).waitFor()
  assert.equal(await guest.getByRole('button', { name: '지원하기', exact: true }).count(), 0)
  assert.equal(await guest.getByRole('link', { name: '지원자 확인', exact: true }).count(), 0)
  assert.ok(await guest.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1))

  for (const route of ['/home', '/intake', '/postings', '/postings/new', '/applications', '/profile',
    '/requests', '/notifications', '/account', '/mypage', '/change', '/developers/1',
    '/projects', '/initial-contract/1', '/selected-contract/1',
    path + '/applications', path + '/recommendations', '/admin']) {
    await go(guest, route)
    await guest.waitForURL(url => url.hash.startsWith('#/login?') && loginTarget(url) === route)
  }
  for (const [tab, destination] of [
    ['mine', '/postings'], ['applied', '/applications'],
    ['mine&posting=' + path.split('/').at(-1), path + '/applications'],
    ['applied&application=42', '/applications?application=42'],
  ]) {
    await go(guest, '/recruitment')
    await guest.getByLabel('공고 제목 검색').waitFor()
    await go(guest, '/recruitment?tab=' + tab)
    await guest.waitForURL(url => url.hash.startsWith('#/login?') && loginTarget(url) === destination)
  }
  await go(guest, detail)
  await prompt.click()
  await guest.waitForURL(url => url.hash.startsWith('#/login?') && loginTarget(url) === detail)
  await guest.getByRole('heading', { name: '내 작업을 이어가세요' }).waitFor()
  guest.off('request', observeGuest)
  assert.deepEqual(forbidden, [], '비회원은 공개 정보 및 인증 상태만 요청해야 합니다.')
  await submitLogin(guest, other.id, password)
  await guest.waitForURL(url => url.hash === '#' + detail)
  await guest.getByRole('heading', { name: revisedTitle, exact: true }).waitFor()
  await guest.getByRole('button', { name: '지원하기', exact: true }).waitFor()
  assert.equal(await prompt.count(), 0)
  await navLink(guest, '딸깍 홈').click()
  await guest.waitForURL(url => url.hash === '#/')
  await guest.getByRole('heading', { level: 1, name: /의뢰부터 검수까지/ }).waitFor()
  await navLink(guest, '내 작업').click()
  await guest.waitForURL(url => url.hash === '#/home')
  await guest.getByRole('heading', { name: other.nickname + '님의 작업', exact: true }).waitFor()
  await go(guest, '/recruitment')
  await guest.getByLabel('공고 제목 검색').waitFor()
  await go(guest, '/admin')
  await guest.waitForURL(url => url.hash === '#/home')
  await guest.getByRole('heading', { name: other.nickname + '님의 작업', exact: true }).waitFor()
  assert.deepEqual(admin, [], '비회원과 일반 회원은 관리자 API를 요청할 수 없습니다.')
  console.log('TEAM_PUBLIC_CHROME_PASS logo search detail reload guest permissions login return member-only admin denial')
}

try {
  browser = await chromium.launch({ executablePath: process.env.DL_CHROME, headless: true })
  const page = await browser.newPage({ viewport: { width: 390, height: 844 } })
  const viewer = await browser.newPage({ viewport: { width: 1440, height: 900 } })
  const guest = await browser.newPage({ viewport: { width: 390, height: 844 } })
  const errors = []
  for (const p of [page, viewer, guest]) {
    p.setDefaultTimeout(12000)
    p.on('pageerror', error => errors.push(error.message))
  }
  await register(page, owner)
  await page.getByText(owner.nickname + ' 님', { exact: true }).waitFor()
  await page.getByRole('link', { name: '의뢰와 초대', exact: true }).click()
  await page.getByRole('button', { name: '새 의뢰 작성' }).click()
  await page.getByLabel('의뢰 제목').fill(title)
  await page.getByLabel('의뢰 내용').fill('손님용 메뉴와 온라인 예약을 만들고 싶습니다.')
  await page.getByRole('button', { name: '의뢰 항목 추가' }).click()
  await page.getByLabel('항목 이름').fill('온라인 예약')
  await page.getByLabel('항목 내용').fill('고객이 예약할 수 있어야 합니다.')
  await page.getByRole('button', { name: '의뢰 초안 저장' }).click()
  await page.getByText('의뢰 초안을 저장했어요.').waitFor()
  await page.getByLabel('모집 마감 (현지 시각)').fill('2000-01-01T09:00')
  await page.getByRole('checkbox', { name: /닉네임과 저장한 의뢰 내용/ }).check()
  await page.getByRole('button', { name: '공고 등록', exact: true }).click()
  await page.getByRole('alert').getByText('모집 마감은 현재 시각 이후로 정해 주세요.').waitFor()
  const deadline = new Date(Date.now() + 3 * 86400000)
  const local = new Date(deadline.getTime() - deadline.getTimezoneOffset() * 60000)
  await page.getByLabel('모집 마감 (현지 시각)').fill(local.toISOString().slice(0, 16))
  await page.getByRole('checkbox', { name: /닉네임과 저장한 의뢰 내용/ }).check()
  await page.getByRole('button', { name: '공고 등록', exact: true }).click()
  await page.getByText('공고를 등록했어요.', { exact: false }).waitFor()
  await go(page, '/postings')
  await card(page, title).getByRole('button', { name: '수정', exact: true }).click()
  assert.equal(await page.getByLabel('공고 제목', { exact: true }).inputValue(), title)
  await page.getByLabel('공고 제목', { exact: true }).fill(revisedTitle)
  await page.getByLabel('설명', { exact: true }).fill('메뉴와 예약 관리 범위를 함께 확인합니다.')
  await page.getByRole('button', { name: '변경 사항 저장' }).click()
  await page.getByRole('heading', { name: revisedTitle, exact: true }).waitFor()


  await register(viewer, other)
  await guestJourney(guest)
  await guest.close()
  await go(viewer, '/recruitment')
  await openPosting(viewer, revisedTitle)
  assert.equal(await viewer.getByRole('button', { name: '공고 수정', exact: true }).count(), 0)
  await viewer.getByText('메뉴와 예약 관리 범위를 함께 확인합니다.', { exact: true }).waitFor()
  await viewer.getByText(owner.nickname, { exact: false }).first().waitFor()
  const cancelTrigger = card(page, revisedTitle).getByRole('button', { name: '모집 취소', exact: true })
  await cancelTrigger.focus()
  await page.keyboard.press('Enter')
  let modal = page.getByRole('dialog', { name: '모집 취소' })
  await modal.waitFor()
  await page.waitForFunction(() =>
    document.querySelector('dialog[open] button[aria-label="닫기"]') === document.activeElement)
  assert.equal(await modal.getByRole('button', { name: '확인하고 처리하기' }).isEnabled(), false)
  await captureRelease(page, '09-postings-keyboard-mobile')
  await page.keyboard.press('Escape')
  await modal.waitFor({ state: 'hidden' })
  await page.waitForFunction(() => document.activeElement?.textContent?.trim() === '모집 취소')
  assert.ok(await cancelTrigger.evaluate(element => element === document.activeElement))
  await card(page, revisedTitle).getByRole('button', { name: '모집 취소', exact: true }).click()
  modal = page.getByRole('dialog', { name: '모집 취소' })
  await modal.getByRole('checkbox', { name: '처리 내용을 확인했습니다.' }).check()
  await modal.getByRole('button', { name: '확인하고 처리하기' }).click()
  await page.getByText(/모집을 취소했습니다/).waitFor()
  await page.getByRole('heading', { name: revisedTitle, exact: true }).waitFor()
  await go(viewer, '/recruitment')
  await viewer.reload()
  await viewer.getByLabel('공고 제목 검색').fill(revisedTitle)
  await viewer.getByText('표시할 공고가 없어요.').waitFor()
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth))

  await page.getByRole('link', { name: '의뢰와 초대', exact: true }).click()
  await page.getByRole('button', { name: '새 의뢰 작성' }).click()
  const deleteTitle = '삭제 검증 ' + stamp
  await page.getByLabel('의뢰 제목', { exact: true }).fill(deleteTitle)
  await page.getByLabel('의뢰 내용', { exact: true }).fill('합성 공고 삭제를 확인합니다.')
  await page.getByRole('button', { name: '의뢰 항목 추가' }).click()
  await page.getByLabel('항목 이름').fill('예약 접수')
  await page.getByLabel('항목 내용').fill('손님의 예약을 받습니다.')
  await page.getByRole('button', { name: '의뢰 초안 저장' }).click()
  await page.getByText('의뢰 초안을 저장했어요.').waitFor()
  await page.getByLabel('모집 마감 (현지 시각)').fill(local.toISOString().slice(0, 16))
  await page.getByRole('checkbox', { name: /닉네임과 저장한 의뢰 내용/ }).check()
  await page.getByRole('button', { name: '공고 등록', exact: true }).click()
  await page.getByText('공고를 등록했어요.', { exact: false }).waitFor()
  await go(page, '/postings')
  await card(page, deleteTitle).getByRole('button', { name: '삭제 또는 취소' }).click()
  const deletion = page.getByRole('dialog', { name: '공고 삭제 또는 모집 취소' })
  assert.equal(await deletion.getByRole('button', { name: '확인하고 처리하기' }).isEnabled(), false)
  await deletion.getByRole('checkbox', { name: '처리 내용을 확인했습니다.' }).check()
  await deletion.getByRole('button', { name: '확인하고 처리하기' }).click()
  await page.getByText('공고를 삭제했습니다.', { exact: true }).waitFor()
  await card(page, deleteTitle).waitFor({ state: 'hidden' })
  await go(viewer, '/recruitment')
  await viewer.reload()
  await viewer.getByLabel('공고 제목 검색').fill(deleteTitle)
  await viewer.getByText('표시할 공고가 없어요.').waitFor()
  console.log('TEAM_DELETE_CHROME_PASS owner confirmation and hidden in both lists')

  await page.getByRole('navigation', { name: '주요 메뉴' }).getByRole('link', { name: '회원정보', exact: true }).click()
  await page.getByLabel('현재 비밀번호').fill(password)
  await page.getByLabel('새 비밀번호', { exact: true }).fill(newPassword)
  await page.getByLabel('새 비밀번호 확인', { exact: true }).fill(newPassword)
  await page.getByRole('button', { name: '비밀번호 변경', exact: true }).click()
  await page.getByText('비밀번호를 변경했습니다.', { exact: false }).waitFor()
  await login(page, owner.id, newPassword)
  await page.getByRole('navigation', { name: '주요 메뉴' }).getByRole('link', { name: '개발자 프로필', exact: true }).click()
  await page.getByLabel('한 줄 소개').fill('예약 웹 개발')
  await page.getByLabel('개발 분야').fill('웹 개발')
  await page.getByRole('button', { name: '프로필 저장', exact: true }).click()
  await page.getByText('프로필을 저장했어요.').waitFor()
  await page.reload()
  await page.getByLabel('한 줄 소개').waitFor()
  assert.equal(await page.getByLabel('한 줄 소개').inputValue(), '예약 웹 개발')
  await page.getByLabel('한 줄 소개').fill('예약·검수 웹 개발')
  await page.getByRole('button', { name: '프로필 저장', exact: true }).click()
  await page.getByText('프로필을 저장했어요.').waitFor()
  await page.reload()
  await page.getByLabel('한 줄 소개').waitFor()
  assert.equal(await page.getByLabel('한 줄 소개').inputValue(), '예약·검수 웹 개발')
  await captureRelease(page, '10-developer-profile-mobile', page.getByLabel('한 줄 소개'))
  console.log('TEAM_PROFILE_CHROME_PASS own profile persisted and reloaded')
  await page.getByRole('button', { name: '로그아웃', exact: true }).click()
  await page.getByLabel('이 로그인에서만').check()
  await page.getByRole('button', { name: '선택한 범위에서 로그아웃' }).click()
  await publicHome(page)
  await navLink(page, '공고 탐색').click()
  await page.getByLabel('공고 제목 검색').waitFor()
  await go(page, '/postings')
  await page.waitForURL(url => url.hash.startsWith('#/login?') && loginTarget(url) === '/postings')
  await page.getByRole('heading', { name: '내 작업을 이어가세요', exact: true }).waitFor()
  await viewer.getByRole('navigation', { name: '주요 메뉴' }).getByRole('link', { name: '회원정보', exact: true }).click()
  await viewer.getByRole('button', { name: '탈퇴 절차 확인' }).click()
  const withdrawal = viewer.getByRole('dialog', { name: '회원탈퇴 확인' })
  await withdrawal.getByText(/공개 프로필에서 내 정보를 숨깁니다/).waitFor()
  await withdrawal.getByLabel('계속하려면 ‘탈퇴’를 입력해 주세요.').fill('탈퇴')
  await withdrawal.getByLabel('처리 내용을 확인했습니다.').check()
  await withdrawal.getByRole('button', { name: '탈퇴 완료하기' }).click()
  await viewer.getByText('탈퇴가 완료되어 로그인이 해제되었습니다.').waitFor()
  await viewer.getByLabel('아이디', { exact: true }).fill(other.id)
  await viewer.getByLabel('비밀번호', { exact: true }).fill(password)
  await viewer.getByRole('button', { name: '로그인', exact: true }).click()
  await viewer.getByRole('alert').waitFor()
  console.log('TEAM_WITHDRAWAL_CHROME_PASS own account withdrawal and blocked relogin')
  assert.deepEqual(errors, [])
  console.log('TEAM_BASIC_CHROME_PASS signup session profile password posting publish list detail revise cancel 390 1440')
} finally {
  if (browser) await browser.close()
  await server.close()
}

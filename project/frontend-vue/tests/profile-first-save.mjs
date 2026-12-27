// Run against run_contract_demo.py only. Creates two new synthetic members.
import assert from 'node:assert/strict'
import { randomUUID } from 'node:crypto'
import { readFile } from 'node:fs/promises'
import { createRequire } from 'node:module'

const { chromium } = createRequire(import.meta.url)(process.env.DL_PLAYWRIGHT || 'playwright')
const port = Number(process.argv[2])
assert.ok(Number.isInteger(port) && port >= 1024 && port <= 65535)
const base = 'http://127.0.0.1:' + port
const file = new URL('../../storage/demo-seed/contract-auto-' + port + '/receipt.json', import.meta.url)
const state = JSON.parse(await readFile(file, 'utf8'))
assert.equal(state.baseUrl, base)
assert.ok(state.url?.startsWith(base + '/team/#/selected-contract/'))
const api = base + '/api/v1'
const browser = await chromium.launch({ executablePath: process.env.DL_CHROME, headless: true })
try {
  for (const width of [1280, 390]) {
    const page = await browser.newPage({ viewport: { width, height: 900 } })
    page.setDefaultTimeout(10000)
    const request = page.request
    const get = async path => {
      const response = await request.get(api + path)
      assert.equal(response.status(), 200, path)
      return (await response.json()).data
    }
    const csrf = await get('/csrf')
    const policy = await get('/registration-policy')
    const headers = { [csrf.headerName]: csrf.token }
    const loginId = 'p_' + randomUUID().slice(0, 8)
    const password = randomUUID() + 'Az9!'
    const signup = await request.post(api + '/members', { headers, data: {
      loginId, password, nickname: loginId, termsVersion: policy.terms.version, privacyVersion: policy.privacy.version,
    } })
    assert.ok(signup.ok(), 'signup ' + signup.status())
    const login = await request.post(api + '/sessions', { headers, data: { loginId, password } })
    assert.ok(login.ok(), 'login ' + login.status())
    const writes = []
    page.on('request', r => {
      if (r.method() !== 'GET' && r.url().startsWith(api + '/members/me/')) {
        writes.push([r.method(), r.url().slice(api.length)])
      }
    })
    const label = name => page.getByLabel(name, { exact: true })
    const button = name => page.getByRole('button', { name, exact: true })
    const confirm = () => page.getByRole('dialog').getByRole('button', { name: '확인' }).click()
    await page.goto(base + '/team/#/profile')
    await label('한 줄 소개').fill('예약 화면 개발')
    await label('개발 분야').fill('웹 개발')
    if (width === 390) {
      await button('프로필 저장').click()
      await confirm()
      assert.equal((await get('/members/me/profile')).isPublic, false)
      writes.length = 0
      await page.reload()
    }
    await label('프로필 공개').check()
    await label('프로젝트명').fill('첫 예약 화면')
    await label('담당 역할').fill('개발')
    await label('구현 내용').fill('예약 시간 선택과 취소 기능 구현')
    await label('프로필 공개').uncheck()
    assert.equal(await label('프로젝트명').inputValue(), '첫 예약 화면')
    await label('프로필 공개').check()
    await button('프로필 저장').click()
    await page.getByRole('alert').filter({ hasText: '사용 기술' }).waitFor()
    await label('사용 기술 검색').fill('Java')
    await button('+ Java 추가').click()
    await label('시작 월').fill('2026-03')
    await label('종료 월').fill('2026-02')
    await button('프로필 저장').click()
    await page.getByRole('alert').filter({ hasText: '종료 월' }).waitFor()
    assert.deepEqual(writes, [])
    await label('진행 중').check()
    await label('AI 추천 참여').check()
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
    await button('프로필 저장').click()
    await confirm()
    assert.deepEqual(writes, [['PUT', '/members/me/profile']])
    await page.reload()
    await page.getByText('첫 예약 화면', { exact: true }).first().waitFor()
    assert.equal(await label('프로필 공개').isChecked(), true)
    assert.equal(await label('AI 추천 참여').isChecked(), true)
    assert.equal(await label('새 작업 가능').isChecked(), false)
    const saved = await get('/members/me/profile')
    assert.equal(saved.skills.length, 1)
    assert.equal(saved.experiences.length, 1)
    assert.equal(saved.experiences[0].endMonth, null)
    await button('프로젝트 추가').click()
    assert.ok(await button('프로필 저장').isDisabled())
    await label('프로젝트명').fill('두 번째 작업')
    await label('담당 역할').fill('기획')
    await label('구현 내용').fill('테스트 시나리오 작성')
    await button('프로젝트 저장').click()
    await confirm()
    assert.equal((await get('/members/me/profile')).experiences.length, 2)
    await label('프로필 공개').uncheck()
    await label('AI 추천 참여').uncheck()
    await button('프로필 저장').click()
    await confirm()
    assert.equal((await get('/members/me/profile')).isPublic, false)
    await page.close()
    console.log('PASS profile', width, 'single PUT, reload, independent settings, second project')
  }
} finally {
  await browser.close()
}

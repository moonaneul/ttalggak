// NFR-06-AC02 / NFR-10-AC02. Render the actual components with isolated HTTP fixtures.
import assert from 'node:assert/strict'
import { createRequire } from 'node:module'
import { fileURLToPath } from 'node:url'
import { build } from 'vite'
import vue from '@vitejs/plugin-vue'

const { chromium } = createRequire(import.meta.url)(process.env.DL_PLAYWRIGHT || 'playwright')
async function checkCopy(locator, expected) {
  await locator.waitFor()
  await locator.scrollIntoViewIfNeeded()
  const copy = await locator.evaluate(el => {
    const range = document.createRange()
    range.selectNodeContents(el)
    const lines = [...range.getClientRects()].filter(line => line.width > 0)
    return {
      text: el.innerText,
      fits: lines.length > 0 && lines.every(line => line.left >= 0 && line.right <= innerWidth)
        && el.scrollHeight <= el.clientHeight + 1 && el.scrollWidth <= el.clientWidth + 1,
    }
  })
  assert.match(copy.text, expected)
  assert.ok(copy.fits, 'Guidance was clipped: ' + copy.text)
}
const root = fileURLToPath(new URL('../', import.meta.url))
const entry = 'virtual:retention-guidance'
const fixture = `
  import { createApp } from 'vue'
  import { createPinia } from 'pinia'
  import { createMemoryHistory, createRouter } from 'vue-router'
  import { useAuthStore } from '/src/team/auth-store'
  import DocumentPanel from '/src/team/DocumentPanel.vue'
  import AccountPage from '/src/team/pages/AccountPage.vue'
  import '/src/review/review.css'
  import '/src/team/account.css'
  import '/src/team/team.css'
  import '/src/team/gallery.css'
  import '/src/team/workflow.css'
  window.renderFixture = async props => {
    const router = createRouter({ history: createMemoryHistory(), routes: [
      { path: '/', component: AccountPage }, { path: '/projects', name: 'my-projects', component: AccountPage }
    ] })
    const pinia = createPinia()
    await useAuthStore(pinia).bootstrap()
    createApp(props ? DocumentPanel : AccountPage, props).use(pinia).use(router).mount('#app')
  }
`
const { output } = await build({
  root, configFile: false, logLevel: 'error',
  plugins: [vue(), { name: 'fixture', resolveId: id => id === entry ? id : null, load: id => id === entry ? fixture : null }],
  build: { write: false, rollupOptions: { input: entry } },
})
const browser = await chromium.launch({ executablePath: process.env.DL_CHROME, headless: true })
try {
  const page = await browser.newPage({ reducedMotion: 'reduce' })
  page.setDefaultTimeout(8000)
  const faults = []
  page.on('pageerror', error => faults.push(error.message))
  const file = { documentId: '71', originalName: '거래자료.txt', owned: true, shareEnabled: true, ownerAiAllowed: true, aiAllowed: false }
  let canWithdraw = true
  let failure
  const changes = []
  await page.route('**/*', route => {
    const request = route.request()
    const path = new URL(request.url()).pathname
    if (path === '/') return route.fulfill({ contentType: 'text/html', body: '<!doctype html><html lang="ko"><body><main id="app"></main></body></html>' })
    const data = {
      '/auth-capabilities': { jwtAvailable: false },
      '/members/me': { memberId: '8', nickname: '참여자', accountType: 'USER', status: 'ACTIVE' },
      '/members/me/security': { passwordChangeAvailable: false },
      '/members/me/profile': null,
      '/members/me/workspaces': { items: [], nextCursor: null },
      '/members/me/withdrawal': { canWithdraw, activeWorkspaces: canWithdraw ? [] : [{ workspaceId: '9', phase: 'NEGOTIATING' }] },
      '/developer-profile-policy': {}, '/social/status': {}, '/social/links': { linked: [] },
      '/csrf': { headerName: 'X-CSRF', token: 'test' },
      '/workspaces/9/documents': { items: [file], nextCursor: null },
    }
    const key = path.slice('/api/v1'.length)
    if (request.method() === 'GET' && Object.hasOwn(data, key)) return route.fulfill({ json: { data: data[key] } })
    if (request.method() === 'PUT' && key === '/documents/71/grants/9') {
      const change = request.postDataJSON()
      changes.push(change)
      if (failure) return route.fulfill({ status: failure.status, json: { error: { code: failure.code } } })
      return route.fulfill({ json: { data: Object.assign(file, change) } })
    }
    faults.push(request.method() + ' ' + path)
    return route.abort()
  })
  const mount = async props => {
    await page.goto('http://127.0.0.1/')
    for (const asset of output) {
      if (asset.type === 'chunk') await page.addScriptTag({ content: asset.code })
      else if (asset.fileName.endsWith('.css')) await page.addStyleTag({ content: asset.source })
    }
    await page.evaluate(options => window.renderFixture(options), props)
  }
  const button = name => page.getByRole('button', { name, exact: true })
  const panel = { scope: 'workspace', targetId: '9', standalone: true }
  for (const width of [320, 1440]) {
    await page.setViewportSize({ width, height: 844 })
    file.owned = file.shareEnabled = true
    await mount(panel)
    const revoke = button('공유 해제')
    const alert = page.getByRole('alert')
    const help = page.locator('#' + await revoke.getAttribute('aria-describedby'))
    const sharing = /일반 파일은 공유를 해제해도 원본이 삭제되지 않아요\. 상대방은 이 프로젝트에서 파일을 다시 내려받을 수 없어요\.\s*확정본의 근거로 보존되는 문서는 공유를 해제할 수 없어요\./
    await checkCopy(help, sharing)
    failure = { status: 409, code: 'STATE_CONFLICT' }
    await revoke.click()
    await alert.filter({ hasText: '확정본의 근거 문서는 공유를 해제할 수 없습니다.' }).waitFor()
    await checkCopy(alert, /‘목록 새로고침’을 눌러 공유 상태를 확인해 주세요\./)
    await checkCopy(help, sharing)
    assert.deepEqual(changes.at(-1), { shareEnabled: false, aiAllowed: false })
    await button('목록 새로고침').click()
    await revoke.waitFor()
    assert.ok(await alert.isHidden())
    await checkCopy(help, sharing)
    await button('이 파일의 AI 사용 허용').click()
    await alert.filter({ hasText: '다른 변경 사항' }).waitFor()
    assert.deepEqual(changes.at(-1), { shareEnabled: true, aiAllowed: true })
    assert.doesNotMatch(await alert.innerText(), /근거 문서/)
    failure = { status: 503, code: 'SERVICE_UNAVAILABLE' }
    await revoke.click()
    await alert.filter({ hasText: '연결 상태' }).waitFor()
    assert.doesNotMatch(await alert.innerText(), /근거 문서/)
    failure = null
    await revoke.click()
    await button('상대에게 공유').waitFor()
    await button('목록 새로고침').click()
    await page.getByText('나만 보기', { exact: true }).waitFor()
    assert.ok(await page.getByText(file.originalName, { exact: true }).isVisible())
    assert.ok(await help.isHidden() && await alert.isHidden())
    file.shareEnabled = true
    await mount({ ...panel, uploadDisabled: true })
    await revoke.waitFor()
    await checkCopy(page.getByText(sharing), sharing)
    file.owned = false
    await mount(panel)
    await page.getByText('상대가 공유함').waitFor()
    assert.equal(await revoke.count(), 0)
    assert.equal(await page.getByText(sharing).count(), 0)
    for (canWithdraw of [false, true]) {
      await mount(null)
      const notice = /탈퇴 후에도 계약과 지급 기록, 거래 근거 문서와 확정된 검수 증빙은 보존됩니다\. 해당 거래 당사자만 기존 권한 범위에서 확인할 수 있어요\. 탈퇴한 계정으로는 열람할 수 없어요\./
      await checkCopy(page.locator('section').getByText(notice), notice)
      await button(canWithdraw ? '회원 탈퇴하기' : '탈퇴 조건 확인').click()
      const dialog = page.getByRole('dialog')
      await checkCopy(dialog.getByText(notice), notice)
      assert.equal(await dialog.getByRole('textbox').count(), Number(canWithdraw))
      const action = button(canWithdraw ? '탈퇴 완료하기' : '탈퇴 요청 접수')
      assert.ok(await action.isDisabled())
      await dialog.getByLabel('처리 내용을 확인했습니다.').check()
      if (canWithdraw) {
        assert.ok(await action.isDisabled())
        await dialog.getByLabel('계속하려면 ‘탈퇴’를 입력해 주세요.').fill('탈퇴')
      } else {
        await dialog.getByText(/계약이 자동으로 종료되지는 않습니다/).waitFor()
      }
      assert.ok(await action.isEnabled())
      assert.doesNotMatch(await dialog.innerText(), /\d+\s*(일|개월|년)|영구 삭제/)
    }
  }
  assert.deepEqual(faults, [])
  console.log('RETENTION_GUIDANCE_CHROME_PASS mock HTTP, owner/recipient, revoke/AI conflict/offline, both withdrawal states, 320/1440')
} finally {
  await browser.close()
}

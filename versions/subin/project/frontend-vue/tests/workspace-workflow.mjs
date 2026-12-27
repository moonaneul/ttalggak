import assert from 'node:assert/strict'
import { createHash } from 'node:crypto'
import { readFile } from 'node:fs/promises'

export async function verifyDocuments({ api, request, home, owner, participant, outsider, draftId, workspace, route }) {
  const bytes = Buffer.from('딸깍 합성 첨부 자료 · 계약 원문과 별개입니다.\n')
  const filename = '합성-예약-요구사항.txt'
  await owner.goto(new URL('/team/#' + route, home).href)
  const panel = owner.locator('details.document-panel').filter({ hasText: '프로젝트 첨부 파일' })
  await panel.locator('summary').click()
  await panel.locator('input[type=file]').setInputFiles({ name: filename, mimeType: 'text/plain', buffer: bytes })
  const collection = '/workspaces/' + workspace + '/documents'
  const [uploaded] = await Promise.all([
    owner.waitForResponse(r => r.request().method() === 'POST' && new URL(r.url()).pathname === '/api/v1' + collection),
    panel.getByRole('button', { name: '첨부하기', exact: true }).click(),
  ])
  assert.equal(uploaded.status(), 201, await uploaded.text())
  await panel.locator('strong').filter({ hasText: filename }).waitFor()
  const ownerDocument = (await api(owner, collection)).items.find(row => row.originalName === filename)
  assert.ok(ownerDocument)
  assert.equal(ownerDocument.sha256, createHash('sha256').update(bytes).digest('hex'))
  assert.equal(ownerDocument.ownerAiAllowed, false)
  const path = '/documents/' + ownerDocument.documentId + '/content'
  assert.equal((await request(participant, path)).status(), 404)
  assert.equal((await request(outsider, path)).status(), 404)

  await participant.goto(new URL('/team/#' + route, home).href)
  const shared = participant.locator('details.document-panel').filter({ hasText: '프로젝트 첨부 파일' })
  const empty = shared.getByText('볼 수 있는 첨부 파일이 없어요.', { exact: true })
  const downloadButton = shared.getByRole('button', { name: '다운로드', exact: true })
  await shared.locator('summary').click()
  await empty.waitFor()
  assert.equal(await shared.getByText(filename, { exact: true }).count(), 0)
  await shared.locator('summary').click()
  await panel.getByRole('button', { name: '상대에게 공유', exact: true }).click()
  await panel.getByRole('button', { name: '공유 해제', exact: true }).waitFor()
  await shared.locator('summary').click()
  await shared.getByText(filename, { exact: false }).waitFor()

  // Interrupt only the first fetch. A transient error must leave an authorized retry available.
  const content = new URL('/api/v1' + path, home).href
  await participant.route(content, intercepted => intercepted.abort('connectionfailed'), { times: 1 })
  await downloadButton.click()
  await shared.getByRole('alert').filter({ hasText: '잠시 후 다시 시도' }).waitFor()
  assert.equal(await shared.getByText(filename, { exact: true }).isVisible(), true)
  const downloadEvent = participant.waitForEvent('download')
  await downloadButton.click()
  const download = await downloadEvent
  assert.equal(download.suggestedFilename(), filename)
  assert.equal(await download.failure(), null)
  assert.deepEqual(await readFile(await download.path()), bytes)
  const recipientDocument = (await api(participant, collection)).items.find(row => row.documentId === ownerDocument.documentId)
  assert.equal(recipientDocument.aiAllowed, false)
  if (draftId) assert.equal((await request(participant, '/drafts/' + draftId + '/documents')).status(), 404)

  await panel.getByRole('button', { name: '공유 해제', exact: true }).click()
  await panel.getByRole('button', { name: '상대에게 공유', exact: true }).waitFor()
  const revoked = participant.waitForResponse(content)
  await downloadButton.click()
  assert.equal((await revoked).status(), 404)
  await shared.getByRole('alert').filter({ hasText: '이 파일을 더 이상 열 수 없어요.' }).waitFor()
  assert.equal(await shared.getByText(filename, { exact: true }).count(), 0)
  assert.equal(await downloadButton.count(), 0)
  assert.equal(await panel.getByText(filename, { exact: true }).isVisible(), true)
  await shared.getByRole('button', { name: '목록 새로고침', exact: true }).click()
  await empty.waitFor()
  await shared.getByText(filename, { exact: false }).waitFor({ state: 'hidden' })
  assert.equal((await request(participant, path)).status(), 404)
  assert.equal((await request(outsider, collection)).status(), 404)
  return ownerDocument.documentId
}

export async function verifyHistory({ api, request, home, owner, participant, outsider, workspace }) {
  await owner.goto(new URL('/team/#/change?workspace=' + workspace, home).href)
  await owner.getByRole('button', { name: '진행 이력 보기', exact: true }).click()
  const history = owner.getByRole('region', { name: '프로젝트 진행 이력' })
  await history.locator('ol li').first().waitFor()
  const path = '/workspaces/' + workspace + '/history'
  const page = await api(owner, path + '?limit=1')
  assert.equal(page.items.length, 1)
  assert.ok(page.nextCursor)
  const next = await api(participant, path + '?limit=1&cursor=' + encodeURIComponent(page.nextCursor))
  assert.notEqual(next.items[0].eventId, page.items[0].eventId)
  assert.equal((await request(outsider, path)).status(), 404)
  return page.items[0].kind
}

export async function verifyFeedback({ api, home, owner, developer, outsider, workspace, developerId }) {
  const url = '/api/v1/workspaces/' + workspace + '/feedback'
  const body = '합의한 검수 항목을 차근차근 설명해 주셨어요.'
  await owner.goto(new URL('/team/#/change?workspace=' + workspace, home).href)
  await owner.getByRole('button', { name: '거래 후기 작성 및 확인', exact: true }).click()
  const region = owner.getByRole('region', { name: '거래 후기' })
  await region.getByLabel('거래 후기', { exact: true }).fill(body)
  await region.getByRole('checkbox', {
    name: '상대방의 공개 개발자 프로필에 후기와 태그가 표시될 수 있고, 제출 후 수정할 수 없음을 확인했어요.',
    exact: true,
  }).check()
  const saved = owner.waitForResponse(response => new URL(response.url()).pathname === url && response.request().method() === 'POST')
  await region.getByRole('button', { name: '후기 제출', exact: true }).click()
  assert.ok((await saved).ok())
  const path = '/developer-profiles/' + developerId + '/feedback'
  assert.equal((await api(outsider, path)).items.some(row => row.body === body), false)
  await api(developer, '/workspaces/' + workspace + '/feedback', 'POST', {
    body: '의뢰 조건과 확인 방법을 미리 정리했습니다.', tags: ['CLEAR'], confirmProfileSharing: true,
  })
  const profile = (await api(outsider, path)).items.find(row => row.body === body)
  assert.ok(profile)
  assert.deepEqual(Object.keys(profile).sort(), ['body', 'feedbackId', 'tags'])
  await api(developer, '/workspaces/' + workspace + '/feedback/report', 'POST', { reason: 'OTHER' })
  assert.equal((await api(outsider, path)).items.some(row => row.feedbackId === profile.feedbackId), false)
  return profile.feedbackId
}

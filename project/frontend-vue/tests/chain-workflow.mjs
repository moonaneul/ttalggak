import assert from 'node:assert/strict'

export async function waitForAnalysis(api, page, run) {
  const until = Date.now() + 45000
  do {
    const result = await api(page, '/ai-runs/' + run)
    if (result.status === 'SUCCEEDED') return result
    assert.ok(!['FAILED', 'STALE'].includes(result.status), JSON.stringify(result.error))
    await new Promise(resolve => setTimeout(resolve, 600))
  } while (Date.now() < until)
  throw new Error('No result for run ' + run)
}

export async function finishProject(api, owner, developer, workspace) {
  const space = '/workspaces/' + workspace
  const agree = () => api(owner, space + '/agreement')
  const epoch = async () => (await api(owner, space)).stateEpoch
  const until = () => new Date(Date.now() + 86_400_000).toISOString()
  const initial = await agree()
  const note = '합성 예약 화면과 일정 조회를 연결했습니다.'
  const shared = await api(developer, space + '/progress', 'POST', { expectedRevisionId: initial.revisionId, note })
  const recent = await api(owner, space + '/history')
  const event = recent.items.find(row => row.eventId === shared.eventId)
  assert.equal(event?.kind, 'PROGRESS_SHARED')
  assert.equal(event.note, note)
  const work = await api(owner, space + '/work-requests', 'POST', {
    baseRevisionId: initial.revisionId, expectedEpoch: await epoch(), targetRequirementIds: [],
    description: '확정된 예약 손님에게 방문 전날 문자 알림을 자동으로 한 번 보내 주세요.',
  })
  const path = '/work-requests/' + work.workRequestId
  const changePolicy = await api(owner, '/ai-change-policy')
  const change = await api(owner, path + '/analyses', 'POST', { expectedVersion: work.rowVersion,
    expectedEpoch: work.stateEpoch, baseRevisionId: initial.revisionId, allowAiUse: true, consentVersion: changePolicy.version })
  await waitForAnalysis(api, owner, change.aiRunId)
  assert.equal((await agree()).revisionId, initial.revisionId)
  const patch = { title: '방문 전날 알림', text: '확정된 예약 고객에게 방문 전날 문자 알림을 한 번 전송합니다.', kind: 'FUNCTION', scopeType: 'INCLUDED',
    criteria: [{ inspectorType: 'CLIENT', method: '검수용 예약을 등록하고 발송 내역을 확인합니다.', expectedResult: '확정 예약에 문자 알림이 한 번 발송됩니다.', environmentNote: '테스트 문자 계정' }] }
  const changeDraft = await api(developer, path + '/change-drafts', 'POST', {
    expectedRequestVersion: work.rowVersion, expectedEpoch: await epoch(), baseRevisionId: initial.revisionId,
    requestKind: 'CHANGE', classificationReason: '양측이 합의한 신규 알림 범위입니다.', amountDeltaWon: 200000, durationDeltaDays: 3, patches: [patch],
  })
  const propose = '/proposals/' + changeDraft.proposalId
  const proposal = await api(developer, propose + '/submit', 'POST', {
    expectedEpoch: changeDraft.stateEpoch, expectedCandidateRevisionId: changeDraft.revisionId,
    expectedCandidateRowVersion: changeDraft.candidateRowVersion, expectedPreviewHash: changeDraft.snapshotHash,
    confirmAgreement: true, expiresAt: until(),
  })
  await api(owner, propose + '/accept', 'POST', { expectedEpoch: proposal.stateEpoch, snapshotHash: proposal.snapshotHash, confirmAgreement: true })
  const agreed = await agree()
  assert.notEqual(agreed.revisionId, initial.revisionId)

  async function delivery(previous = null, corrections = []) {
    const testInput = previous ? '재납품 확인용 예약' : '최초 확인용 예약'
    const draft = await api(developer, space + '/deliveries', 'POST', {
      revisionId: agreed.revisionId, expectedEpoch: await epoch(), previousDeliveryId: previous?.deliveryId ?? null,
      releaseRef: previous ? 'v2-synthetic-fix' : 'v1-synthetic', notes: '합성 시연용 납품',
      artifacts: [{ label: '검수 증빙', url: 'https://example.com/synthetic-review' }],
      checks: agreed.contract.criteria.map(row => ({ criterionId: row.id, result: 'PASS', evidence: '개발자가 합성 환경에서 확인했습니다.',
        verification: { testEnvironment: 'Chrome 합성 시험', testInput, evidenceArtifactIndices: [0] } })), corrections,
    })
    const proof = row => ({ revisionId: row.revisionId, expectedEpoch: row.stateEpoch, expectedDeliveryHash: row.deliveryHash })
    const submitted = await api(developer, '/deliveries/' + draft.deliveryId + '/submit', 'POST', proof(draft))
    const stored = await api(owner, '/deliveries/' + draft.deliveryId)
    assert.equal(stored.deliveryHash, submitted.deliveryHash)
    assert.ok(stored.checks.length > 0)
    for (const check of stored.checks) {
      assert.equal(check.verification.testInput, testInput)
      assert.deepEqual(check.verification.evidenceArtifactIds, [stored.artifacts[0].artifactId])
    }
    const accessed = await api(owner, '/deliveries/' + draft.deliveryId + '/access-confirmation', 'POST', proof(submitted))
    assert.ok(accessed.accessConfirmedAt)
    return api(developer, '/deliveries/' + draft.deliveryId + '/request-review', 'POST', proof(accessed))
  }
  const inspectionPath = row => '/inspections/' + row.inspectionId
  const inspectionBasis = row => ({ expectedVersion: row.rowVersion, expectedEpoch: row.stateEpoch })
  const first = await delivery()
  const guidePolicy = await api(owner, '/ai-review-guide-policy')
  const guide = await api(owner, inspectionPath(first) + '/guides', 'POST', {
    ...inspectionBasis(first), revisionId: first.revisionId, deliveryId: first.deliveryId,
    expectedEvidenceEpoch: first.delivery.evidenceEpoch, allowAiUse: true, consentVersion: guidePolicy.version,
  })
  await waitForAnalysis(api, owner, guide.aiRunId)
  assert.equal((await api(owner, inspectionPath(first))).status, 'OPEN')
  const firstCriterion = first.criteria.find(row => row.title === patch.title) ?? first.criteria[0]
  const observe = (row, failId) => api(owner, inspectionPath(row) + '/observations', 'POST', {
    ...inspectionBasis(row), observations: row.criteria.map(criterion => ({ criterionId: criterion.criterionId,
      result: criterion.criterionId === failId ? 'FAIL' : 'PASS', actualResult: criterion.criterionId === failId
        ? '방문 전날 알림이 두 번 발송됐습니다.' : '계약 조건대로 확인했습니다.',
      evidenceArtifactIds: [row.delivery.artifacts[0].artifactId] })),
  })
  const failed = await observe(first, firstCriterion.criterionId)
  const correction = await api(owner, inspectionPath(failed) + '/changes-request', 'POST', {
    ...inspectionBasis(failed), criterionIds: [firstCriterion.criterionId], message: '중복 문자 발송을 수정해 주세요.',
  })
  const second = await delivery(correction.delivery, correction.correctionRequests.map(row => ({
    criterionId: row.criterionId, workRequestId: row.workRequestId, correctionText: '중복 발송 원인을 수정했습니다.',
    verificationText: '동일 예약에는 알림이 한 번만 발송됩니다.', evidenceArtifactIndex: 0,
  })))
  assert.equal(second.attemptNo, 2)
  assert.notEqual(second.delivery.artifacts[0].artifactId, first.delivery.artifacts[0].artifactId)
  assert.equal(second.revisionId, agreed.revisionId)
  const passed = await observe(second)
  const approved = await api(owner, inspectionPath(passed) + '/accept', 'POST', { ...inspectionBasis(passed), confirmAcceptance: true })
  const settlement = await api(owner, space + '/settlement', 'POST', { revisionId: agreed.revisionId,
    deliveryId: approved.deliveryId, inspectionId: approved.inspectionId, expectedAgreementHash: agreed.snapshotHash,
    expectedDeliveryHash: approved.delivery.deliveryHash, expectedInspectionVersion: approved.rowVersion, expectedEpoch: await epoch() })
  const basis = row => ({ expectedVersion: row.rowVersion, expectedEpoch: row.stateEpoch, basisHash: row.basisHash })
  const paid = await api(owner, `/settlements/${settlement.settlementId}/payments`, 'POST', {
    ...basis(settlement), amountWon: settlement.agreedTotalWon, paidOn: new Intl.DateTimeFormat('sv-SE', { timeZone: 'Asia/Seoul' }).format(new Date()),
    methodMemo: '합성 외부 지급 기록', supersedesRecordId: null, evidenceUrl: 'https://example.com/synthetic-receipt',
  })
  const payment = paid.payments[0]
  assert.equal(payment.evidenceUrl, 'https://example.com/synthetic-receipt')
  const receipt = await api(developer, `/payment-records/${payment.paymentRecordId}/receipt`, 'POST', {
    ...basis(paid), expectedPaymentVersion: payment.rowVersion, decision: 'CONFIRM', reason: null,
  })
  const settled = await api(owner, `/settlements/${settlement.settlementId}/complete`, 'POST', { ...basis(receipt), confirmComplete: true })
  await api(owner, space + '/completion', 'POST', { ...basis(settled), confirmComplete: true })
  assert.equal((await api(owner, space)).phase, 'CLOSED_NORMAL')
  return { change: change.aiRunId, guide: guide.aiRunId, finalRevision: agreed.revisionId, settlement: settlement.settlementId }
}

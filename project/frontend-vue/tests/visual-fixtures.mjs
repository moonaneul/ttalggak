// Deterministic browser-only samples. These records do not measure model quality.
// Nothing in the application imports this file. Unhandled requests never reach Spring.
const list = (items = []) => ({ items, nextCursor: null })
const policy = { version: 'demo-v1', content: '화면 검증을 위한 합성 자료만 사용합니다.' }
const member = { memberId: '90', loginId: 'atelier', nickname: '나무공방', accountType: 'USER', status: 'ACTIVE' }
const day = offset => new Date(Date.now() + offset * 86400000).toISOString()
const job = (aiRunId, result) => ({ aiRunId, status: 'SUCCEEDED', result, error: null })

function project(workspaceId, title, phase, mySide, counterpartNickname, contractVersion, agreedAmountWon, durationDays, label) {
  return { workspaceId, title, phase, mySide, counterpartNickname, contractVersion, agreedAmountWon, durationDays,
    counterpartId: '60' + workspaceId, entryRoute: 'POSTING', stateEpoch: 6, archived: false,
    currentRevisionId: contractVersion ? workspaceId + contractVersion : null, nextAction: { label, canAct: true } }
}

const candidates = [
  ['5004', '창고지기', '소규모 창고의 재고와 주문 관리', ['Vue', 'Spring Boot', 'MySQL'], '부품 창고 재고 입출고 기록',
    '부품 창고에서 입출고 이력을 기록하고 품목별 재고를 조회하는 기능을 만들었습니다.'],
  ['5064', '모아랩', '매장 운영과 정산 자동화', ['React', 'Java', 'PostgreSQL'], '자재 입출고 이력 조회',
    '매장별 자재가 들어오고 나간 수량을 날짜순으로 조회하는 화면을 개발했습니다.'],
  ['5044', '다온웹', '발주부터 재고 확인까지 이어지는 업무 화면', ['Vue', 'TypeScript', 'Python'], '공방 자재 현황판',
    '자재의 입고량과 출고량을 기록하고 담당자가 잔여 수량을 확인할 수 있도록 구현했습니다.'],
  ['5026', '기록상점', '수기 업무의 디지털 전환', ['Spring', 'MyBatis', 'MariaDB'], '비품 관리 대장',
    '비품 입출고 기록을 전산화하고 월별 재고 내역을 내려받는 기능을 만들었습니다.'],
].map(([memberId, nickname, headline, skills, title, quote], index) => ({
  memberId, nickname, headline, skills, experienceTitles: [title], reasons: ['입출고 이력 · 관련 구현 기록 · «' + quote + '»'],
  matchedItemIds: index % 2 ? ['61'] : ['61', '62'], unverifiedItemIds: index % 2 ? ['62'] : [],
}))
const items = [['입출고 이력', '비품이 들어오고 나간 수량을 기록합니다.'], ['재고 조회', '품목별 남은 수량을 한눈에 확인합니다.']]
  .map(([title, text], i) => ({ itemId: String(i + 61), itemKey: 'key-' + i, kind: 'FEATURE', audience: 'OWNER', state: 'KNOWN', title, text }))
function posting(postingId, title, brief, amount, status = 'OPEN') {
  return { postingId, title, brief, status, ownerNickname: member.nickname, postingRevisionId: postingId + '0', rowVersion: 1,
    recruitDeadline: day(14), budgetMode: 'AMOUNT', budgetAmountWon: amount, deadlineMode: 'DATE',
    desiredCompletionDate: day(42).slice(0, 10), items: postingId === '24' ? items : [] }
}

function contractFor(p) {
  const definitions = p.workspaceId === '1' ? [
    ['장비 대여 신청', '회원이 장비와 날짜를 선택해 대여를 신청합니다.', '대여 목록에 신청한 장비와 날짜가 표시됩니다.'],
    ['대여 취소', '이용 24시간 전까지 신청을 취소할 수 있습니다.', '취소한 장비는 같은 날짜에 다시 신청할 수 있습니다.'],
    ['전날 문자 알림', '확정 예약에 한해 이용 하루 전 문자를 한 번 보냅니다.', '취소한 예약을 제외한 확정 건에만 알림이 한 번 기록됩니다.'],
  ] : [['방문 예약', '방문 날짜와 인원을 입력합니다.', '예약이 목록에 표시됩니다.']]
  const contract = {
    parties: { clientId: '90', developerId: p.counterpartId }, amountWon: p.agreedAmountWon, durationDays: p.durationDays, terms: {},
    scheduleAndReview: {}, items: definitions.map(([name, description], i) => ({ name, description, requirementId: String(i+1), scopeType: 'INCLUDED' })),
    criteria: definitions.map(([name, , expectedResult], i) => ({ id: String(i+1), requirementId: String(i+1), expectedResult, isRequired: true,
      method: name + ' 후 결과 확인', environmentJson: '{}', inspectorType: 'CLIENT' })),
    payments: [{ sequenceNo: 1, amount: p.agreedAmountWon, conditionText: '최종 검수 합격 후 지급', dueDate: null }],
  }
  return { workspaceId: p.workspaceId, revisionId: p.currentRevisionId, versionNo: p.contractVersion, snapshotHash: 'demo-' + p.workspaceId,
    confirmedAt: day(-15), decisions: [], contract }
}

export async function mockTeam(page, options = {}) {
  let signedIn = !options.guest
  const projects = [
    project('1', '공방 장비 대여 사이트', options.changeMode ? 'DEVELOPING' : 'REVIEWING', 'CLIENT', '나무웹', 2, 2500000, 25, options.changeMode ? '작업 범위를 확인해 주세요.' : '납품본을 검수해 주세요.'),
    project('2', '레스토랑 예약 관리', 'DEVELOPING', 'DEVELOPER', '오늘식당', 1, 3000000, 21, '납품할 자료를 준비해 주세요.'),
    project('3', '학원 수강 신청', 'NEGOTIATING', 'CLIENT', '배움스튜디오', null, null, null, '계약 조건을 확인해 주세요.'),
  ]
  const postings = [
    posting('24', '공방 비품 입출고 관리', '비품이 창고로 들어오고 나간 이력과 현재 재고를 한눈에 보고 싶습니다.', 2400000),
    posting('25', '목공 수업 예약 페이지', '수강생이 원하는 회차를 선택하고 신청할 수 있게 해 주세요.', 1600000, 'PAUSED'),
    posting('26', '공방 장비 대여 사이트', '장비별 대여 현황과 예약을 관리합니다.', 2500000, 'MATCHED'),
  ]
  const applications = candidates.slice(0, 2).map((c, i) => ({
    applicationId: String(41 + i), applicantId: c.memberId, applicantNickname: c.nickname, postingId: '24', postingRevisionId: '240',
    applicationRevisionId: '5' + i, rowVersion: 1, quoteAmountWon: 2200000 + 300000 * i, durationDays: 18 + 3*i,
    availableStartDate: day(9).slice(0, 10), status: 'SUBMITTED', additionalCosts: '별도 협의', workPlan: '목록 화면과 입력 기능을 순서대로 구현합니다.',
    answers: items.map(({ itemId, text }, k) => i && k ? { itemId, state: 'DISCUSS', text: '실시간 수량 표시는 협의가 필요합니다.' }
      : { itemId, state: 'INCLUDED', text }),
  }))
  const basis = contractFor(projects[0])
  const delivery = { deliveryId: '71', revisionId: basis.revisionId, deliveryNo: 1, status: 'SUBMITTED', releaseRef: 'v1.0',
    notes: '대여 신청과 취소, 문자 알림을 확인해 주세요.', submittedAt: day(-1), accessConfirmedAt: day(0),
    deliveryHash: 'demo-delivery', evidenceEpoch: 1, stateEpoch: 6, basisCurrent: true, previousDeliveryId: null, corrections: [],
    artifacts: [{ artifactId: '91', label: '장비 대여 검수 자료', url: 'https://example.invalid/workshop' }],
    checks: basis.contract.criteria.map((c, i) => ({
      criterionId: c.id, result: 'PASS', evidence: '테스트 계정으로 확인했습니다.',
      verification: i === 0 ? {
        testEnvironment: 'Chrome · 합성 기기', testInput: '작업대 A, 오후 1시\n예약 번호 ' + 'X'.repeat(54),
        evidenceArtifactIds: ['91'],
      } : undefined,
    })),
  }
  const inspection = { workspaceId: '1', inspectionId: '81', deliveryId: '71', revisionId: basis.revisionId, attemptNo: 1, rowVersion: 1,
    stateEpoch: 6, status: 'OPEN', basisCurrent: true, delivery, reviewDeadlineAt: day(5), helpRequestIds: [], correctionRequests: [],
    criteria: basis.contract.criteria.map((c, i) => ({ criterionId: c.id, title: basis.contract.items[i].name, expectedResult: c.expectedResult,
      method: c.method, required: true, environmentNote: '검수용 계정 사용', developerResult: 'PASS', developerEvidence: '확인 완료',
      result: 'UNCHECKED', actualResult: '', evidenceArtifactIds: [] })),
  }
  const guide = id => job(id, {
    guide_items: inspection.criteria.map((c, i) => ({ criterion_id: c.criterionId, expected_result: c.expectedResult,
      steps: [['작업대 A와 사흘 뒤 날짜를 선택하세요.', '대여를 신청하고 내 대여 목록을 여세요.'],
        ['방금 신청한 대여를 취소하세요.', '같은 날짜와 장비로 다시 신청하세요.'],
        ['전날 알림 시험을 실행하세요.', '확정 예약과 취소 예약의 발송 기록을 비교하세요.']][i],
      source_ids: ['agreement-12-criterion-' + c.criterionId, 'delivery-71-check-' + c.criterionId] })),
    missing_environment: [], execution_status: 'NOT_EXECUTED', overall_acceptance: 'NOT_DECIDED',
  })
  let review = guide('501')
  const analysis = job('401', {
    classification_candidate: 'CONTRACT_CHANGE_CANDIDATE',
    explanation: '현행 계약은 이용 전날 한 번만 문자를 보냅니다. 당일 알림을 추가하면 발송 시점과 횟수가 달라집니다.',
    questions: ['당일 몇 시에 알릴까요?', '변경된 문자 발송 비용은 어떻게 정할까요?'], source_ids: ['agreement-12-requirement-3'],
  })
  const requests = []
  const inquiries = []
  const draft = { ...postings[0], draftId: '31', editable: true, consultationAnswers: [], scopeHash: 'demo-draft' }
  const consult = job('601', { suggested_items: items.map(item => ({ item_id: item.itemId, title: item.title, text: item.text, state: 'KNOWN',
    source_ids: ['draft-31-item-' + item.itemId] })), questions: [{ question_id: 'q1', question: '입출고 내역을 누가 수정할 수 있나요?', reason: '사용자별 권한이 정해지지 않았어요.' }] })
  let recommendation = options.emptyStart ? null : job('301', null)
  const unexpected = []
  await page.route('**/api/v1/**', async route => {
    const req = route.request()
    const { pathname, searchParams } = new URL(req.url())
    const path = pathname.replace(/^\/api\/v1/, '')
    const method = req.method()
    const ok = data => route.fulfill({ json: { data } })
    const fail = status => route.fulfill({ status, json: { error: { code: status === 401 ? 'AUTHENTICATION_REQUIRED' : 'RESOURCE_NOT_FOUND' } } })
    const [, group, id, sub] = path.split('/')
    if (path === '/auth-capabilities') return ok({ jwtAvailable: false })
    if (path === '/csrf') return ok({ headerName: 'X-CSRF-TOKEN', token: 'visual-test' })
    if (path === '/social/status') return ok({ testSignupEnabled: false, kakaoEnabled: false, naverEnabled: false, pendingProvider: null })
    if (path === '/registration-policy') return ok({ status: 'DRAFT', terms: policy, privacy: policy })
    if (path === '/sessions' && method === 'POST') { signedIn = true; return ok(member) }
    if (path === '/sessions/current') { signedIn = false; return ok(true) }
    if (method === 'GET' && path === '/postings') return ok(list(postings.slice(0, 1)))
    if (method === 'GET' && /^\/postings\/\d+$/.test(path)) {
      const posting = postings.find(p => p.postingId === id)
      return posting ? ok(posting) : fail(404)
    }
    if (!signedIn) {
      if (path !== '/members/me' || method !== 'GET') unexpected.push('guest ' + method + ' ' + path)
      return fail(401)
    }
    if (path === '/members/me') return ok(member)
    if (path === '/members/me/workspaces') return ok(list(projects.filter(p =>
      p.archived === (searchParams.get('archive') === 'ONLY') && ['ALL', p.mySide].includes(searchParams.get('side') || 'ALL') &&
      ['ALL', p.phase].includes(searchParams.get('phase') || 'ALL'))))
    if (path === '/members/me/postings') return ok(list(postings))
    if (path === '/members/me/support-invitations') return ok(list(searchParams.get('box') === 'SENT' ? inquiries : []))
    if (group === 'postings') {
      const posting = postings.find(p => p.postingId === id)
      if (!posting) return fail(404)
      if (sub === 'applications') return ok(list(id === '24' ? applications : []))
      if (sub === 'support-invitations') {
        const invite = { ...req.postDataJSON(), expiresAt: day(5), status: 'PENDING', postingId: id, invitationId: '81', rowVersion: 1 }
        inquiries.push(invite)
        return ok(invite)
      }
      if (sub === 'recommendations') {
        if (method === 'POST') { recommendation = job('302', null); return ok({ aiRunId: '302', status: 'PENDING' }) }
        return ok({ job: recommendation, developers: !recommendation || options.noMatch ? [] : candidates, eligibleCandidateCount: 85,
          consideredCandidateCount: 20, coverageLimited: true })
      }
    }
    if (group === 'applications') {
      const app = applications.find(a => a.applicationId === id)
      if (!app) return fail(404)
      if (!sub) return ok(app)
      if (sub === 'latest-selection-offer') return ok(null)
      if (sub === 'clarifications') return ok(list())
      if (sub === 'analyses') return ok({ applicationId: id, postingRevisionId: app.postingRevisionId, applicationRevisionId: app.applicationRevisionId,
        applicationVersion: 1, basisCurrent: true, job: job('71' + id, { findings: app.answers.map(a => ({
          item_id: a.itemId, status: a.state === 'DISCUSS' ? 'NEEDS_CONFIRMATION' : 'INCLUDED',
          explanation: a.state === 'DISCUSS' ? '재고 갱신 시점은 제안에서 확정하지 않았어요.' : '제출한 내용에 포함돼요.',
          question: a.state === 'DISCUSS' ? '수량이 변경되는 즉시 반영되나요?' : null, source_ids: ['application-' + app.applicationRevisionId + '-item-' + a.itemId],
        })) }) })
    }
    if (path === '/developer-profile-versions' && method === 'GET') {
      const ids = (searchParams.get('ids') || '').split(',')
      return ok(candidates.filter(c => ids.includes(c.memberId)).map(c => ({ memberId: c.memberId, rowVersion: 1 })))
    }
    if (group === 'developer-profiles') {
      const candidate = candidates.find(c => c.memberId === id)
      if (!candidate) return fail(404)
      const profile = { memberId: id, headline: candidate.headline, bio: candidate.reasons[0].split('«')[1].slice(0, -1), field: 'WEB',
        isPublic: true, matchingOptIn: true, availableForNewWork: true, rowVersion: 1,
        skills: candidate.skills.map((name, i) => ({ skillId: String(i+1), name, code: name })),
        experiences: [{ title: candidate.experienceTitles[0], experienceId: '1', rowVersion: 1, roleName: '서비스 개발',
          summary: candidate.reasons[0].split('«')[1].slice(0, -1), startMonth: '2025-01', endMonth: '2025-10', ongoing: false, portfolioUrl: null }] }
      return ok(sub === 'feedback' ? { ...list(), headline: profile.headline, bio: profile.bio } : profile)
    }
    if (path === '/members/me/security') return ok({ passwordChangeAvailable: true })
    if (path === '/members/me/withdrawal') return ok({ canWithdraw: false, activeWorkspaces: projects, request: null, nextAction: 'RESOLVE_ACTIVE_WORKSPACES' })
    if (path === '/social/links') return ok({ linked: [], pendingProvider: null, confirmationId: null })
    if (path === '/members/me/profile' && method === 'GET') return ok(null)
    if (path === '/developer-profile-policy') return ok({ version: policy.version, publicNotice: policy.content, recommendationNotice: policy.content })
    if (path.startsWith('/ai-') && path.endsWith('-policy')) return ok(policy)
    if (group === 'workspaces') {
      const p = projects.find(p => p.workspaceId === id)
      if (!p) return fail(404)
      if (!sub) return ok({ ...p, currentDeliveryId: id === '1' && !options.changeMode ? '71' : null })
      if (sub === 'my-archive') { p.archived = req.postDataJSON().archived; return ok(p) }
      if (sub === 'agreement') return ok(contractFor(p))
      if (sub === 'deliveries') return ok(list(id === '1' && !options.changeMode ? [delivery] : []))
      if (sub === 'inspections') return ok(list(id === '1' && !options.changeMode ? [inspection] : []))
      if (sub === 'versions') return ok({ ...list([{ ...contractFor(p), amountWon: p.agreedAmountWon, durationDays: p.durationDays }]),
        workspaceId: id, currentRevisionId: p.currentRevisionId })
      if (sub === 'work-requests') {
        if (method === 'POST') {
          const request = { ...req.postDataJSON(), workRequestId: '29', stateEpoch: 6, rowVersion: 1, kind: 'CHANGE', status: 'WAITING', basisCurrent: true }
          requests.push(request)
          return ok(request)
        }
        return ok(list(requests.filter(r => r.baseRevisionId === p.currentRevisionId)))
      }
    }
    if (path === '/deliveries/71') return ok(delivery)
    if (path === '/inspections/81') return ok(inspection)
    if (path === '/inspections/81/guides') {
      if (method === 'POST') {
        if (options.reviewDelay) await new Promise(resolve => setTimeout(resolve, options.reviewDelay))
        review = guide('502')
        return ok({ aiRunId: '502', status: 'PENDING' })
      }
      return ok({ job: review, basisCurrent: true })
    }
    if (path === '/work-requests/29/events' && method === 'GET' && requests.length) return ok(list())
    if (path === '/work-requests/29/analyses') return ok(method === 'POST' ? { aiRunId: '401', status: 'PENDING' } : { job: analysis, basisCurrent: true })
    if (group === 'ai-runs') {
      if (sub === 'consent' && method === 'DELETE' && id === recommendation?.aiRunId) { recommendation = null; return ok(true) }
      if (id === '401') return ok(analysis)
      if (id === review.aiRunId) return ok(review)
      if (id === '601') return ok(consult)
    }
    if (path === '/drafts/31/consultations') return ok(method === 'POST' ? consult : list([consult]))
    if (path === '/drafts' && method === 'GET') return ok(list([draft]))
    if (path === '/drafts/31' || (path === '/drafts' && method === 'POST')) {
      if (method !== 'GET') Object.assign(draft, req.postDataJSON())
      return ok(draft)
    }
    if (method === 'GET' && /\/(documents|proposals|history|notifications|tasks|invitations|applications|skills)$/.test(path)) return ok(list())
    unexpected.push(method + ' ' + path)
    return fail(404)
  })
  return { unexpected }
}

import { request, mutate, publicGet, publicPost } from './session-api-client'
import type { ConfirmedVersion, Inspector } from './contract-types'
import { normalizeContractIds } from './contract-types'
export { ApiError } from './session-api-client'
export type ContractEntry = { route: 'DIRECT_INVITATION' | 'POSTING'; sourceId: string }
export type Project = {
  entryRoute: 'DIRECT_INVITATION' | 'POSTING'
  phase: string
  workspaceId: string; title: string; mySide: 'CLIENT' | 'DEVELOPER'; currentRevisionId: string | null; archived: boolean; currentDeliveryId?: string | null
  nextAction: DashboardAction | null
  contractEntry?: ContractEntry | null
}
export type DashboardAction = {
  code: string; label: string; targetType: string; targetId: string; canAct: boolean; blockedReason: string | null
  dueAt?: string | null; overdue?: boolean
}
export type TaskGroup = {
  scopeKind: string; scopeId: string; workspaceId: string | null; title: string; mySide: string; phase: string;
  myTasks: DashboardAction[]; waitingForOther: DashboardAction[]; notices: string[]
  contractEntry?: ContractEntry | null
}
export type Agreement = ConfirmedVersion
export type ChangeRequest = {
  description: string; basisCurrent: boolean; status: string; kind: string
  workRequestId: string; baseRevisionId: string; rowVersion: number; stateEpoch: number
  desiredBy: string | null; targetRequirementIds: string[]
  originInspectionId?: string | null
}
export type ManualRequestKind = 'QUESTION' | 'CORRECTION' | 'CHANGE' | 'UNKNOWN'
export type CorrectionAction = 'START_WORK' | 'SUBMIT_RESULT' | 'CONFIRM' | 'REQUEST_REWORK'
export type WorkRequestEvent = {
  id: string; type: 'CLASSIFIED' | CorrectionAction; actorId: string; createdAt: string
  detail: { kind?: ManualRequestKind; note?: string; evidenceUrl?: string }
}
export type ChangeCriterionInput = { inspectorType: Inspector; method: string; expectedResult: string; environmentNote: string }
export type ChangeScopeInput = {
  requirementId: string | null; title: string; text: string; kind: 'FUNCTION' | 'QUALITY' | 'DELIVERABLE'
  scopeType: 'INCLUDED' | 'EXCLUDED'; criteria: ChangeCriterionInput[]
}
export type ChangeConditionsInput = {
  taxType: string; startMode: string; startDate: string | null
  reviewDays: number; recheckDays: number; reviewStartRule: string; explicitReviewDate: string | null
  paymentClause: string; paymentDueDate: string | null; additionalCosts: string
  sourceCodeClause: string; defectSupportClause: string; cancellationClause: string
}
export type ChangeDraftInput = {
  requestKind: 'CHANGE' | 'CORRECTION'; classificationReason: string; amountDeltaWon: number; durationDeltaDays: number
  patches: ChangeScopeInput[]
  conditions?: ChangeConditionsInput
  counterProposalId?: string
  aiRunId?: string
}
export type Policy = { version: string; content: string }
export type DraftResult = {
  classification_candidate: 'IN_SCOPE_CORRECTION_CANDIDATE' | 'CONTRACT_CHANGE_CANDIDATE' | 'NEEDS_CLARIFICATION'
  related_requirement_ids?: string[]; explanation: string; questions: string[]; source_ids: string[]
}
export type Job<T = DraftResult> = {
  aiRunId: string; status: 'PENDING' | 'RUNNING' | 'SUCCEEDED' | 'FAILED' | 'STALE'
  result: T | null; error: { code: string } | null
}

export type DeliveryCheckVerification = { testEnvironment: string; testInput: string; evidenceArtifactIds: string[] }
export type DeliveryCheck = {
  criterionId: string; result: 'PASS' | 'FAIL' | 'NOT_RUN'; evidence: string
  verification?: DeliveryCheckVerification
}
export type DeliveryCheckInput = Omit<DeliveryCheck, 'verification'> & {
  verification?: { testEnvironment: string; testInput: string; evidenceArtifactIndices: number[] }
}
export type DeliveryCorrection = {
  criterionId: string; workRequestId: string; correctionText: string; verificationText: string
}
export type Delivery = {
  deliveryId: string; workspaceId: string; revisionId: string; deliveryNo: number; status: string; releaseRef: string; notes: string
  previousDeliveryId: string | null; deliveryHash: string; evidenceEpoch: number; stateEpoch: number
  basisCurrent: boolean; submittedAt: string | null; accessConfirmedAt: string | null
  artifacts: { artifactId: string; label: string; url: string }[]
  checks: DeliveryCheck[]
  corrections: (DeliveryCorrection & { correctionId?: string; observedProblem: string; artifactId: string | null })[]
}
export type DeliveryInput = {
  revisionId: string; expectedEpoch: number; previousDeliveryId: string | null; releaseRef: string; notes: string
  artifacts: { label: string; url: string }[]; checks: DeliveryCheckInput[]
  corrections: (DeliveryCorrection & { evidenceArtifactIndex: number | null })[]
}
type Workspace = { phase: string; currentRevisionId: string | null; currentDeliveryId: string | null; stateEpoch: number }
export type InspectionResult = 'UNCHECKED' | 'PASS' | 'FAIL' | 'BLOCKED' | 'EVIDENCE_PENDING' | 'RECHECK'
export type InspectionObservation = {
  criterionId: string; result: InspectionResult; actualResult: string; evidenceArtifactIds: string[]
}
export type Inspection = {
  acceptanceBlockReason?: string | null
  inspectionId: string; workspaceId: string; deliveryId: string; revisionId: string; attemptNo: number;
  rowVersion: number; stateEpoch: number; status: string; basisCurrent: boolean
  criteria: (InspectionObservation & { title: string; expectedResult: string; method: string; required: boolean;
    environmentNote: string; developerResult: DeliveryCheck['result'] | null; developerEvidence: string | null })[]
  delivery: Delivery
  reviewDeadlineAt: string | null
  reviewTiming?: { startRule: string; startsAt: string | null; durationDays: number; recheck: boolean } | null
  helpRequestIds: string[]
  correctionRequests: { workRequestId: string; criterionId: string; status: string }[]
}
export type Guide = {
  guide_items: { criterion_id: string; expected_result: string; steps: string[]; source_ids: string[] }[];
  missing_environment: string[]; execution_status: 'NOT_EXECUTED'; overall_acceptance: 'NOT_DECIDED';
}

export const api = request
export function post<T>(path: string, body: unknown, key?: string) {
  return mutate<T>(path, 'POST', body, key)
}
export const write = <T>(method: string, path: string, body: unknown, key?: string, version?: number) =>
  mutate<T>(path, method, body, key, version)

export const currentMember = () => api<{ memberId: string; loginId: string; nickname: string }>('/members/me')
export const socialStatus = () => publicGet<{
  testSignupEnabled: boolean; kakaoEnabled: boolean; naverEnabled: boolean; pendingProvider: 'kakao' | 'naver' | null
}>('/social/status')
export const registrationPolicy = () => publicGet<{ terms: Policy; privacy: Policy }>('/registration-policy')
export const localSignup = (loginId: string, password: string, nickname: string,
  termsVersion: string, privacyVersion: string) =>
  publicPost<{ nickname: string }>('/members', { loginId, password, nickname, termsVersion, privacyVersion })
export const cancelSocialSignup = () => publicPost<boolean>('/social/cancel', {})
export const socialSignup = (nickname: string, termsVersion: string, privacyVersion: string,
  termsAgreed: boolean, privacyAgreed: boolean) =>
  publicPost<{ nickname: string }>('/social/signup', {
    nickname, termsVersion, privacyVersion, termsAgreed, privacyAgreed,
  })
export type Skill = { skillId: string; code: string; name: string }
export type ExperienceInput = {
  title: string; roleName: string; summary: string; startMonth: string | null
  endMonth: string | null; ongoing: boolean; portfolioUrl: string | null
}
export type Experience = ExperienceInput & { experienceId: string; rowVersion: number }
export type DeveloperProfile = {
  headline: string; bio: string; field: string; skills: Skill[]; experiences: Experience[]
  isPublic: boolean; matchingOptIn: boolean; availableForNewWork: boolean; rowVersion: number
}
type ProfileInput = Pick<DeveloperProfile, 'headline' | 'bio' | 'field' | 'isPublic' | 'matchingOptIn' | 'availableForNewWork'>
  & { skills: { skillId: string }[]; expectedRowVersion: number; consentVersion: string
      firstExperience?: ExperienceInput & { expectedVersion: number } }
type ExperienceSaved = { experience: Experience; profileRowVersion: number }

export const myProfile = () => api<DeveloperProfile | null>('/members/me/profile')
export type DeveloperDirectoryEntry = {
  memberId: string; nickname: string; headline: string; field: string
  availableForNewWork: boolean; experienceCount: number; skills: string[]
}
export function developerDirectory(search: string, cursor?: string) {
  const query = new URLSearchParams({ q: search })
  if (cursor) query.set('cursor', cursor)
  return api<{ items: DeveloperDirectoryEntry[]; nextCursor: string | null }>('/developer-profiles?' + query)
}
export const developerProfile = (memberId: string) => api<DeveloperProfile | null>('/developer-profiles/' + memberId)
export const profilePolicy = () => api<{
  version: string; publicNotice: string; recommendationNotice: string
}>('/developer-profile-policy')
export const searchSkills = (term: string) =>
  api<{ items: Skill[] }>('/skills?' + new URLSearchParams({ q: term, limit: '30' }))
export const saveProfile = (input: ProfileInput, key: string) =>
  write<DeveloperProfile>('PUT', '/members/me/profile', input, key)
export const saveExperience = (id: string | null, input: ExperienceInput & { expectedVersion: number }, key: string) =>
  id ? write<ExperienceSaved>('PATCH', '/members/me/experiences/' + id, input, key)
    : post<ExperienceSaved>('/members/me/experiences', input, key)
export const deleteExperience = (id: string, version: number, key: string) =>
  write<{ profileRowVersion: number }>('DELETE', '/members/me/experiences/' + id, undefined, key, version)

export function projectList(cursor?: string, includeArchived = false) {
  const query = new URLSearchParams()
  if (cursor) query.set('cursor', cursor)
  if (includeArchived) query.set('archive', 'ALL')
  const search = query.toString()
  return api<{ items: Project[]; nextCursor: string | null }>(
    '/members/me/workspaces' + (search ? '?' + search : ''),
  )
}
export const taskList = (cursor?: string) => api<{ items: TaskGroup[]; nextCursor: string | null }>(
  '/members/me/tasks' + (cursor ? '?cursor=' + encodeURIComponent(cursor) : ''),
)
export const currentProject = (id: string) => api<Workspace>('/workspaces/' + id)
export const currentAgreement = (id: string) => api<Agreement>('/workspaces/' + id + '/agreement').then(normalizeContractIds)
export const getPolicy = () => api<Policy>('/ai-change-policy')
export const registerRequest = (id: string, baseRevisionId: string, expectedEpoch: number,
  description: string, key: string, targetRequirementIds: string[] = []) =>
  post<ChangeRequest>('/workspaces/' + id + '/work-requests', {
    baseRevisionId, expectedEpoch, description, desiredBy: null, targetRequirementIds,
  }, key)
export const editWorkRequest = (request: ChangeRequest, description: string, desiredBy: string | null, key: string,
  targetRequirementIds = request.targetRequirementIds) =>
  write<ChangeRequest>('PATCH', '/work-requests/' + encodeURIComponent(request.workRequestId), {
    expectedVersion: request.rowVersion, expectedEpoch: request.stateEpoch, baseRevisionId: request.baseRevisionId,
    description, desiredBy, targetRequirementIds,
  }, key)
export const classifyWorkRequest = (request: ChangeRequest, kind: ManualRequestKind, key: string) =>
  write<ChangeRequest>('PATCH', '/work-requests/' + request.workRequestId + '/classification', {
    expectedVersion: request.rowVersion, expectedEpoch: request.stateEpoch, kind,
  }, key)
export const recordCorrection = (request: ChangeRequest, action: CorrectionAction, note: string, evidenceUrl: string, key: string) =>
  post<ChangeRequest>('/work-requests/' + request.workRequestId + '/events', {
    expectedVersion: request.rowVersion, expectedEpoch: request.stateEpoch, action, note, evidenceUrl,
  }, key)
export const createChangeDraft = (request: ChangeRequest, input: ChangeDraftInput, key: string) =>
  post('/work-requests/' + encodeURIComponent(request.workRequestId) + '/change-drafts', {
    ...input, expectedRequestVersion: request.rowVersion, expectedEpoch: request.stateEpoch,
    baseRevisionId: request.baseRevisionId,
  }, key)
export const startAnalysis = (request: ChangeRequest, consentVersion: string, key: string) =>
  post<Job>('/work-requests/' + request.workRequestId + '/analyses', {
    expectedVersion: request.rowVersion, expectedEpoch: request.stateEpoch,
    baseRevisionId: request.baseRevisionId, allowAiUse: true, consentVersion,
  }, key)
export const readAnalysis = (id: string, signal: AbortSignal) => api<Job>('/ai-runs/' + id, { signal })
export const listDeliveries = (workspace: string, cursor?: string, revisionId?: string) => {
  const query = new URLSearchParams()
  if (cursor) query.set('cursor', cursor)
  if (revisionId) query.set('revisionId', revisionId)
  return api<{ items: Delivery[]; nextCursor: string | null }>('/workspaces/' + workspace + '/deliveries'
    + (query.size ? '?' + query : ''))
}
export const getDelivery = (id: string) => api<Delivery>('/deliveries/' + id)
export const createDelivery = (workspace: string, input: DeliveryInput, key: string) =>
  post<Delivery>('/workspaces/' + workspace + '/deliveries', input, key)
export function advanceDelivery(row: Delivery, action: 'request-review', key: string): Promise<Inspection>
export function advanceDelivery(row: Delivery, action: 'submit' | 'access-confirmation', key: string): Promise<Delivery>
export function advanceDelivery(row: Delivery, action: string, key: string) {
  return post<Delivery | Inspection>('/deliveries/' + row.deliveryId + '/' + action, {
    revisionId: row.revisionId, expectedEpoch: row.stateEpoch, expectedDeliveryHash: row.deliveryHash,
  }, key)
}
export const listInspections = (workspace: string, cursor?: string, revisionId?: string) => {
  const query = new URLSearchParams()
  if (cursor) query.set('cursor', cursor)
  if (revisionId) query.set('revisionId', revisionId)
  return api<{ items: Inspection[]; nextCursor: string | null }>('/workspaces/' + workspace + '/inspections'
    + (query.size ? '?' + query : ''))
}
export const submitInspection = (row: Inspection, action: 'observations' | 'changes-request' | 'accept',
  details: { observations: InspectionObservation[] } | { criterionIds: string[]; message: string }
    | { confirmAcceptance: true }, key: string) =>
  post<Inspection>('/inspections/' + row.inspectionId + '/' + action, {
    expectedVersion: row.rowVersion, expectedEpoch: row.stateEpoch, ...details,
  }, key)
export type InspectionHelp = {
  helpRequestId: string; inspectionId: string; deliveryId: string; status: 'OPEN' | 'ANSWERED' | 'CLOSED'
  rowVersion: number; inspectionVersion: number; stateEpoch: number; basisCurrent: boolean
  criterionIds: string[]; nextCursor: string | null
  responses: { responseId: string; respondedBy: string; instructions: string; evidenceText: string; createdAt: string }[]
}
export const requestInspectionHelp = (row: Inspection, criterionIds: string[], key: string) =>
  post<InspectionHelp>('/inspections/' + row.inspectionId + '/help-requests', {
    expectedVersion: row.rowVersion, expectedEpoch: row.stateEpoch, criterionIds,
  }, key)
export const readInspectionHelp = (id: string, cursor?: string | null) =>
  api<InspectionHelp>('/inspection-help/' + encodeURIComponent(id) + (cursor ? '?' + new URLSearchParams({ cursor }) : ''))
export const replyInspectionHelp = (help: InspectionHelp, instructions: string, evidenceText: string, key: string) =>
  post<InspectionHelp>('/inspection-help/' + help.helpRequestId + '/responses', {
    expectedVersion: help.rowVersion, expectedInspectionVersion: help.inspectionVersion,
    expectedEpoch: help.stateEpoch, instructions, evidenceText,
  }, key)
export const getInspection = (id: string) => api<Inspection>('/inspections/' + id)
export const getReviewPolicy = () => api<Policy>('/ai-review-guide-policy')
export const startReview = (row: Inspection, consentVersion: string, key: string) =>
  post<Job<Guide>>('/inspections/' + row.inspectionId + '/guides', {
    expectedVersion: row.rowVersion, expectedEpoch: row.stateEpoch, revisionId: row.revisionId,
    deliveryId: row.deliveryId, expectedEvidenceEpoch: row.delivery.evidenceEpoch, allowAiUse: true, consentVersion,
  }, key)
export const latestReview = (inspection: string) =>
  api<{ job: Job<Guide> | null; basisCurrent: boolean; inspectionId: string; deliveryId: string; inspectionVersion: number; evidenceEpoch: number }>('/inspections/' + inspection + '/guides')
export const readReview = (id: string, signal: AbortSignal) => api<Job<Guide>>('/ai-runs/' + id, { signal })

export type PaymentRecord = {
  paymentRecordId: string; rowVersion: number; amountWon: number; paidOn: string; methodMemo: string
  status: 'PENDING' | 'CONFIRMED' | 'DISPUTED'; supersedesRecordId: string | null; receiptReason: string | null
  receiptAt: string | null
  evidenceUrl?: string | null
}
export type Settlement = {
  settlementId: string; basisHash: string; basisCurrent: boolean; rowVersion: number; stateEpoch: number
  revisionId: string; deliveryId: string; inspectionId: string; agreementHash: string
  status: 'OPEN' | 'COMPLETE'; agreedTotalWon: number; receivedTotalWon: number; pendingTotalWon: number
  remainingWon: number; unresolvedDisputes: number; payments: PaymentRecord[]
}
export type Completion = {
  workspaceId: string; snapshotHash: string; completedAt: string
  summary: {
    finalAgreement: Agreement; settlement: Settlement
    finalDeliveryId: string; acceptedInspectionId: string
    deliveries: Pick<Delivery, 'deliveryId' | 'deliveryNo'>[]
    inspections: Pick<Inspection, 'inspectionId' | 'attemptNo'>[]
  }
}
const settlementBasis = (row: Settlement) => ({
  expectedVersion: row.rowVersion, expectedEpoch: row.stateEpoch, basisHash: row.basisHash,
})
export const getSettlement = (workspace: string) => api<Settlement>('/workspaces/' + workspace + '/settlement')
const normalizeCompletion = (view: Completion): Completion => ({ ...view, summary: {
  ...view.summary, finalAgreement: normalizeContractIds(view.summary.finalAgreement),
} })
export const getCompletion = (workspace: string) => api<Completion>('/workspaces/' + workspace + '/completion').then(normalizeCompletion)
export const startSettlement = (workspace: string, agreement: Agreement, row: Inspection, key: string) =>
  post<Settlement>('/workspaces/' + workspace + '/settlement', {
    revisionId: agreement.revisionId, deliveryId: row.deliveryId, inspectionId: row.inspectionId,
    expectedAgreementHash: agreement.snapshotHash, expectedDeliveryHash: row.delivery.deliveryHash,
    expectedInspectionVersion: row.rowVersion, expectedEpoch: row.stateEpoch,
  }, key)
export const recordExternalPayment = (row: Settlement, input: {
  amountWon: number; paidOn: string; methodMemo: string; supersedesRecordId: string | null
  evidenceUrl?: string
}, key: string) => post<Settlement>('/settlements/' + row.settlementId + '/payments', {
  ...settlementBasis(row), ...input,
}, key)
export const recordReceipt = (row: Settlement, payment: PaymentRecord, decision: 'CONFIRM' | 'DISPUTE', reason: string | null, key: string) =>
  post<Settlement>('/payment-records/' + payment.paymentRecordId + '/receipt', {
    ...settlementBasis(row), expectedPaymentVersion: payment.rowVersion, decision, reason,
  }, key)
export const completeSettlement = (row: Settlement, key: string) =>
  post<Settlement>('/settlements/' + row.settlementId + '/complete', { ...settlementBasis(row), confirmComplete: true }, key)
export const completeProject = (workspace: string, row: Settlement, key: string) =>
  post<Completion>('/workspaces/' + workspace + '/completion', { ...settlementBasis(row), confirmComplete: true }, key).then(normalizeCompletion)

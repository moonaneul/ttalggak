import { api, post } from './change-api'
import { publicGet } from './session-api-client'
import type { DeveloperProfile } from './change-api'
import type { InitialDraft, IntakeDraft, RequestItem, Scope } from './intake-api'

export type Posting = {
  postingId: string; postingRevisionId: string; rowVersion: number; status: string
  matchingRoutes?: string[]
  title: string; brief: string; ownerNickname: string; recruitDeadline: string
  budgetMode: 'NEGOTIABLE' | 'AMOUNT'; budgetAmountWon: number | null
  deadlineMode: 'NEGOTIABLE' | 'DATE'; desiredCompletionDate: string | null
  items: (RequestItem & { itemId: string })[]
}
export type Answer = { itemId: string; state: 'INCLUDED' | 'EXCLUDED' | 'DISCUSS' | 'UNANSWERED'; text: string }
export type Listing = Pick<Posting, 'postingId' | 'title' | 'status' | 'recruitDeadline' | 'budgetAmountWon'>
export type ApplicationDraft = {
  quoteAmountWon: number | null
  durationDays: number | null
  availableStartDate: string
  workPlan: string
  additionalCosts: string
}
export function applicationRoute(route?: string) {
  switch (route) {
    case 'DIRECT_APPLICATION': return '직접 지원'
    case 'DIRECT_INVITE': return '의뢰인의 요청 후 지원'
    case 'AI_RECOMMENDATION_INVITE': return '의뢰인의 요청 후 지원 (AI 추천)'
    default: return '지원 경로 미확인'
  }
}

export type Application = {
  route?: string
  applicationId: string; applicationRevisionId: string; postingId: string; postingRevisionId: string
  applicantId: string; status: string; closeReason?: string | null; rowVersion: number; quoteAmountWon: number; durationDays: number
  answers: Answer[]; workPlan: string; additionalCosts: string; availableStartDate: string | null
  profileSnapshot?: DeveloperProfile | null
  itemTitles?: Record<string, string> | null
}
export type ApplicationRevision = Pick<Application, 'applicationRevisionId' | 'postingRevisionId' | 'quoteAmountWon'
  | 'durationDays' | 'availableStartDate' | 'answers' | 'workPlan' | 'additionalCosts' | 'itemTitles'> & {
  revisionNo: number; current: boolean; submittedAt: string
}
type ApplicationHistory = { items: ApplicationRevision[]; nextCursor: string | null }
export function getApplicationHistory(applicationId: string, revisionId?: string, cursor?: string) {
  const query = new URLSearchParams({ limit: '10' })
  if (revisionId) query.set('revisionId', revisionId)
  else if (cursor) query.set('cursor', cursor)
  return api<ApplicationHistory>('/applications/' + encodeURIComponent(applicationId) + '/revisions?' + query)
}
export const answerLabels: Record<string, string> = { INCLUDED: '포함', EXCLUDED: '제외', DISCUSS: '협의', UNANSWERED: '미답변' }
export const applicationLabels: Record<string, string> = {
  SUBMITTED: '지원 접수', RECONFIRM: '재확인 필요', OFFERED: '선정 응답 대기', ACCEPTED: '선정 수락',
  WITHDRAWN: '지원 철회', CLOSED: '지원 종료', NOT_SELECTED: '미선정',
}
export type PendingSelection = Pick<Offer, 'offerId' | 'expiresAt'>
export type ApplicationSummary = Pick<Application, 'applicationId' | 'postingId' | 'applicantId' | 'quoteAmountWon'
  | 'durationDays' | 'status' | 'closeReason' | 'route'> & { applicantNickname?: string | null; pendingSelection?: PendingSelection | null }

export function applicationState(application: Pick<ApplicationSummary, 'status' | 'closeReason' | 'pendingSelection'>) {
  if (application.status === 'SUBMITTED' && application.pendingSelection) return 'OFFERED'
  return application.status === 'CLOSED' && application.closeReason === 'NOT_SELECTED' ? 'NOT_SELECTED' : application.status
}
export type Offer = {
  offerId: string; applicationId: string; postingId: string; status: string; workspaceId: string | null; expiresAt: string
  basisCurrent: boolean; currentApplicationVersion: number; applicationRevisionId: string; postingRevisionId: string
}
export type Thread = {
  threadId: string; rowVersion: number; itemId: string; question: string; basisCurrent: boolean; status: string
  latestReply: { replyId: string; proposedTerm: string; answer: string; additionalAmountWon: number; additionalDays: number } | null
}
export type Selection = { replyId: string; expectedThreadVersion: number; finalText: string; scopeType: Scope }
async function pages<T>(path: string, read: typeof publicGet) {
  const rows: T[] = []
  let cursor: string | null = null
  do {
    const page: { items: T[]; nextCursor: string | null } = await read(path + (cursor ? (path.includes('?') ? '&' : '?') + new URLSearchParams({cursor}) : ''))
    rows.push(...page.items)
    cursor = page.nextCursor
  } while (cursor)
  return rows
}
export const allPages = <T>(path: string) => pages<T>(path, api)
// Only these two endpoints expose the public posting snapshot (FR-04).
export const publicListings = (q = '') => pages<Listing>(q ? '/postings?' + new URLSearchParams({ q }) : '/postings', publicGet)
export const publicPosting = (id: string) => publicGet<Posting>('/postings/' + encodeURIComponent(id))
export const getApplication = (id: string) => api<Application>('/applications/' + id)
export const getSelectionOffer = (id: string) => api<Offer>('/selection-offers/' + id)
export const latestOffer = (id: string) => api<Offer | null>('/applications/' + id + '/latest-selection-offer')
export const threads = (id: string) => allPages<Thread>('/applications/' + id + '/clarifications')
export const basis = (a: Application) => ({
  expectedApplicationVersion: a.rowVersion, postingRevisionId: a.postingRevisionId, applicationRevisionId: a.applicationRevisionId,
})
export const publish = (draft: IntakeDraft, deadline: string, key: string) =>
  post<Posting>('/postings', { draftId: draft.draftId, expectedDraftVersion: draft.rowVersion,
    recruitDeadline: new Date(deadline).toISOString(), confirmPublicContent: true }, key)
export const startContract = (workspace: string, app: Application, expectedEpoch: number, key: string) =>
  post<InitialDraft>('/workspaces/' + workspace + '/revisions', { ...basis(app), expectedEpoch }, key)
export const applyReplies = (workspace: string, app: Application, draft: InitialDraft, selections: Selection[], key: string) =>
  post<InitialDraft>('/workspaces/' + workspace + '/clarification-applications', {
    ...basis(app), expectedEpoch: draft.stateEpoch, expectedDraftVersion: draft.rowVersion,
    candidateRevisionId: draft.revisionId, selections,
  }, key)

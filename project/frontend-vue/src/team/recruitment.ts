import { api, post } from './change-api'
import { publicGet } from './session-api-client'
import type { DeveloperProfile } from './change-api'
import type { InitialDraft, IntakeDraft, RequestItem, Scope } from './intake-api'

export type Posting = {
  postingId: string; postingRevisionId: string; rowVersion: number; status: string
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
export type Application = {
  applicationId: string; applicationRevisionId: string; postingId: string; postingRevisionId: string
  applicantId: string; status: string; rowVersion: number; quoteAmountWon: number; durationDays: number
  answers: Answer[]; workPlan: string; additionalCosts: string; availableStartDate: string | null
  profileSnapshot?: DeveloperProfile | null
}
export type Offer = {
  offerId: string; applicationId: string; status: string; workspaceId: string | null; expiresAt: string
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

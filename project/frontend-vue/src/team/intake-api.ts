import { api, post, write } from './change-api'

type Page<T> = { items: T[]; nextCursor: string | null }
export type RequestItem = {
  itemId: string | null; itemKey: string | null; title: string; text: string
  kind: 'FEATURE' | 'CONDITION'; audience: 'CUSTOMER' | 'OWNER' | 'COMMON'
  state: 'KNOWN' | 'UNDECIDED' | 'EXCLUDED'
}
export type DraftInput = {
  title: string; brief: string; items: RequestItem[]; budgetMode: 'NEGOTIABLE' | 'AMOUNT'; budgetAmountWon: number | null
  deadlineMode: 'NEGOTIABLE' | 'DATE'; desiredCompletionDate: string | null
}
type DraftSummary = { draftId: string; title: string; rowVersion: number; editable: boolean }
export type IntakeDraft = DraftInput & DraftSummary & {
  scopeHash: string
  consultationAnswers: { aiRunId: string; questionId: string; questionText: string; answerText: string }[]
}
export type Invitation = {
  invitationId: string; senderId: string; recipientId: string; status: string; expiresAt: string
  snapshotHash: string; basisCurrent: boolean; workspaceId: string | null; draftSnapshot: IntakeDraft
}
export type Scope = 'INCLUDED' | 'EXCLUDED' | 'DEFERRED'
export type ContractItem = { postingItemId: string | null; replyId: string | null; requirementId: string; title: string; text: string; scopeType: Scope; draftItemId: string | null }
export type InitialDraft = {
  applicationVersion: number; applicationRevisionId: string | null; postingRevisionId: string | null
  revisionId: string; rowVersion: number; stateEpoch: number; snapshotHash: string; status: string; basisCurrent: boolean
  totalAmountWon: number; durationDays: number; items: ContractItem[]
  terms: { supplement?: Record<string, string> }
}
export type ContractSnapshot = {
  amountWon: number; durationDays: number
  parties: { clientId: string; developerId: string }
  terms: { supplement?: Record<string, string>; invitationId?: string; applicationRevisionId?: string; change?: {
    workRequestId: string; baseRevisionId: string; baseSnapshotHash: string; classificationReason: string
    amountDeltaWon: number; durationDeltaDays: number; baseAmountWon: number; baseDurationDays: number; requestKind: string
  } }
  scheduleAndReview: Record<string, string | number | null>
  items: { title?: string; name?: string; description: string; scopeType: Scope; requirementId: string }[]
  criteria: { id: string; method: string; expectedResult: string; environmentJson: string; requirementId: string; inspectorType: string; isRequired: boolean }[]
  payments: { sequenceNo: number; amount: number; conditionText: string; dueDate: string | null }[]
}
export type Proposal = {
  proposalId: string; workspaceId: string; revisionId: string; status: string; snapshotHash: string
  proposerId: string; responderId: string; candidateRowVersion: number; stateEpoch: number; basisCurrent: boolean
  canAccept: boolean; expiresAt: string | null; contract: ContractSnapshot
  decisions: { actorId: string; action: string; snapshotHash: string; createdAt: string }[]
}

export type ConfirmedVersion = Pick<Proposal, 'workspaceId' | 'revisionId' | 'snapshotHash' | 'contract' | 'decisions'> & {
  versionNo: number; confirmedAt: string
}
export type VersionSummary = Pick<ConfirmedVersion, 'revisionId' | 'snapshotHash' | 'versionNo' | 'confirmedAt'> & {
  amountWon: number; durationDays: number
}
type VersionPage = Page<VersionSummary> & { workspaceId: string; currentRevisionId: string | null }
export const listVersions = (workspace: string, cursor?: string | null) =>
  api<VersionPage>('/workspaces/' + encodeURIComponent(workspace) + '/versions?' +
    new URLSearchParams(cursor ? { limit: '10', cursor } : { limit: '10' }))
export const getVersion = (workspace: string, versionNo: number) =>
  api<ConfirmedVersion>('/workspaces/' + encodeURIComponent(workspace) + '/agreement?versionNo=' + versionNo)

const query = (cursor?: string) => cursor ? '?' + new URLSearchParams({ cursor }) : ''
export const listDrafts = (cursor?: string) => api<Page<DraftSummary>>('/drafts' + query(cursor))
export const getDraft = (id: string) => api<IntakeDraft>('/drafts/' + id)
export const saveDraft = (draft: IntakeDraft | null, input: DraftInput, key: string) =>
  write<IntakeDraft>(draft ? 'PATCH' : 'POST', draft ? '/drafts/' + draft.draftId : '/drafts',
    { ...input, expectedVersion: draft?.rowVersion ?? null }, key)
export const listInvitations = (box: 'SENT' | 'RECEIVED', cursor?: string) =>
  api<Page<Invitation>>('/members/me/invitations?' + new URLSearchParams(cursor ? { box, cursor } : { box }))
export const getInvitation = (id: string) => api<Invitation>('/invitations/' + id)
export const invite = (draft: IntakeDraft, developerLoginId: string, key: string) =>
  post<Invitation>('/drafts/' + draft.draftId + '/direct-invitations', {
    developerLoginId, expectedDraftVersion: draft.rowVersion, scopeHash: draft.scopeHash,
  }, key)
export const decideInvitation = (invitation: Invitation, action: 'accept' | 'decline' | 'cancel', key: string) =>
  post<Invitation>('/invitations/' + invitation.invitationId + '/' + action, { snapshotHash: invitation.snapshotHash }, key)
export const latestInitial = (workspace: string) =>
  api<InitialDraft | null>('/workspaces/' + workspace + '/revisions/latest-initial')
export const proposals = (workspace: string, cursor?: string) =>
  api<Page<Proposal>>('/workspaces/' + workspace + '/proposals' + query(cursor))
export const getProposal = (id: string) => api<Proposal>('/proposals/' + id)
export const saveDirectDraft = (workspace: string, input: {
  expectedEpoch: number; expectedDraftVersion: number; amountWon: number; durationDays: number
  items: { draftItemId: string; text: string; scopeType: Scope }[]
}, key: string) => write<InitialDraft>('PUT', '/workspaces/' + workspace + '/direct-contract-draft', input, key)
function applicationBasis(draft: InitialDraft) {
  if (!draft.applicationRevisionId) return {}
  return {
    expectedApplicationVersion: draft.applicationVersion,
    applicationRevisionId: draft.applicationRevisionId,
    postingRevisionId: draft.postingRevisionId,
  }
}
export const supplementDraft = (workspace: string, draft: InitialDraft, terms: object, key: string) =>
  write<InitialDraft>('PATCH', '/workspaces/' + workspace + '/revisions/' + draft.revisionId,
    { ...terms, ...applicationBasis(draft), expectedDraftVersion: draft.rowVersion, expectedEpoch: draft.stateEpoch }, key)
export const prepareProposal = (workspace: string, draft: InitialDraft, key: string) =>
  post<Proposal>('/workspaces/' + workspace + '/proposals', {
    candidateRevisionId: draft.revisionId, expectedEpoch: draft.stateEpoch,
    expectedDraftVersion: draft.rowVersion, expectedPreviewHash: draft.snapshotHash,
  }, key)
export const submitProposal = (proposal: Proposal, expiresAt: string, key: string) =>
  post<Proposal>('/proposals/' + proposal.proposalId + '/submit', {
    expectedCandidateRevisionId: proposal.revisionId, expectedCandidateRowVersion: proposal.candidateRowVersion,
    expectedEpoch: proposal.stateEpoch, expectedPreviewHash: proposal.snapshotHash, expiresAt, confirmAgreement: true,
  }, key)
export const decideProposal = (proposal: Proposal, action: 'accept' | 'reject' | 'withdraw', key: string) =>
  post<Proposal>('/proposals/' + proposal.proposalId + '/' + action, {
    snapshotHash: proposal.snapshotHash, expectedEpoch: proposal.stateEpoch, confirmAgreement: action === 'accept',
  }, key)
export const copyInitialDraft = (workspace: string, draft: InitialDraft, key: string) =>
  post<InitialDraft>('/workspaces/' + workspace + '/revisions/' + draft.revisionId + '/copy', {
    ...applicationBasis(draft), expectedEpoch: draft.stateEpoch,
  }, key)

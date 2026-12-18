export type Scope = 'INCLUDED' | 'EXCLUDED' | 'DEFERRED'
export type Inspector = 'CLIENT' | 'DEVELOPER' | 'EXTERNAL_REPORT'

export type ContractSnapshot = {
  amountWon: number; durationDays: number
  parties: { clientId: string; developerId: string }
  terms: { supplement?: Record<string, string>; invitationId?: string; applicationRevisionId?: string; change?: {
    workRequestId: string; baseRevisionId: string; baseSnapshotHash: string; classificationReason: string
    amountDeltaWon: number; durationDeltaDays: number; baseAmountWon: number; baseDurationDays: number; requestKind: string
    requestVersion?: number; counterProposalId?: string
  } }
  scheduleAndReview: Record<string, string | number | null>
  items: { title?: string; name?: string; description: string; kind?: string; scopeType: Scope; requirementId: string }[]
  criteria: { id: string; method: string; expectedResult: string; environmentJson: string; requirementId: string; inspectorType: Inspector; isRequired: boolean }[]
  payments: { sequenceNo: number; amount: number; conditionText: string; dueDate: string | null }[]
}

export type ConfirmedVersion = {
  workspaceId: string; revisionId: string; snapshotHash: string; contract: ContractSnapshot
  versionNo: number; confirmedAt: string
  decisions: { actorId: string; action: string; snapshotHash: string; createdAt: string }[]
}

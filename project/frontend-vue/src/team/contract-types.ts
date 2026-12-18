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
  workspaceId: string; revisionId: string; snapshotHash: string; contract: ContractSnapshot; sourceContract?: unknown
  versionNo: number; confirmedAt: string
  decisions: { actorId: string; action: string; snapshotHash: string; createdAt: string }[]
}

// Stored contract snapshots may contain numeric IDs, while the delivery and request APIs use strings.
// Normalize only the view data. The server's original snapshot hash remains the consent basis.
export function normalizeContractIds<T extends { contract: ContractSnapshot; sourceContract?: unknown }>(view: T): T {
  const id = (value: string | number) => {
    if (typeof value === 'number' && !Number.isSafeInteger(value)) throw new Error('계약 항목 번호를 정확히 확인할 수 없어요.')
    return String(value)
  }
  const { contract } = view
  return { ...view, sourceContract: view.sourceContract ?? contract, contract: {
    ...contract,
    items: contract.items.map(item => ({ ...item, requirementId: id(item.requirementId) })),
    criteria: contract.criteria.map(criterion => ({ ...criterion, id: id(criterion.id), requirementId: id(criterion.requirementId) })),
  } }
}

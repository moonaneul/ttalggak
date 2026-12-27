import { request, mutate } from './session-api-client'

export type ClosureBasis = {
  revisionId: string; version: number; epoch: number; phase: string
  deliveryId: string | null; inspectionId: string | null
  agreedWon: number; receivedWon: number; remainingWon: number
  payments: { paymentId: string; amountWon: number; status: string }[]
  outstandingRequests: { requestId: string; status: string; description: string }[]
}
export type ClosureTerms = {
  reason: string; remainingIssues: string; issueAgreement: string; paymentAgreement: string
}
export type ClosureDecision = 'ACCEPT' | 'REJECT' | 'WITHDRAW'
export type ClosureProposal = {
  id: string; status: 'PENDING' | 'APPROVED' | 'REJECTED' | 'WITHDRAWN' | 'STALE'
  snapshotHash: string; snapshot: ClosureTerms & { basis: ClosureBasis }
  mine: boolean; basisCurrent: boolean
  decisions: { action: string; createdAt: string }[]
}
export type ClosureState = {
  phase: string; basis: ClosureBasis | null; basisHash: string | null; proposal: ClosureProposal | null
}
const route = (workspace: string) => '/workspaces/' + workspace + '/early-closure'
export const earlyClosure = (workspace: string, proposalId?: string) =>
  request<ClosureState>(route(workspace) + (proposalId ? '?' + new URLSearchParams({ proposalId }) : ''))
export const proposeClosure = (workspace: string, input: ClosureTerms & { expectedEpoch: number; expectedBasisHash: string }, key: string) =>
  mutate<ClosureProposal>(route(workspace), 'POST', { ...input, confirm: true }, key)
export const decideClosure = (workspace: string, proposal: ClosureProposal, decision: ClosureDecision, key: string) =>
  mutate<ClosureProposal>(route(workspace) + '/' + proposal.id + '/decision', 'POST', {
    decision, snapshotHash: proposal.snapshotHash, confirm: true,
  }, key)

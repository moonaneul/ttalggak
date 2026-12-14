import type { Job, Policy } from '../change-api'
import type { Page } from '../policy-api'
import { mutate, request } from '../session-api-client'

export type Candidate = {
  memberId: string
  nickname: string
  headline: string
  skills: string[]
  experienceTitles: string[]
  reasons: string[]
  matchedItemIds: string[]
  unverifiedItemIds: string[]
}

export type Recommendation = {
  job: Job<unknown> | null
  developers: Candidate[]
  eligibleCandidateCount: number
  consideredCandidateCount: number
  coverageLimited: boolean
}

export type SupportRequest = {
  invitationId: string
  postingId: string
  postingRevisionId: string
  recipientId: string
  message: string
  expiresAt: string
  status: string
  rowVersion: number
}

const postingPath = (id: string) => '/postings/' + encodeURIComponent(id)
export const getRecommendation = (id: string) => request<Recommendation>(postingPath(id) + '/recommendations')
export const getRecommendationPolicy = () => request<Policy>('/ai-recommendation-policy')
export const revokeRecommendation = (runId: string, key: string) =>
  mutate<unknown>('/ai-runs/' + encodeURIComponent(runId) + '/consent', 'DELETE', undefined, key)
export const startRecommendation = (id: string, expectedVersion: number, consentVersion: string, key: string) =>
  mutate<Pick<Job, 'aiRunId' | 'status'>>(postingPath(id) + '/recommendations', 'POST', {
    expectedVersion, consentVersion, allowAiUse: true,
  }, key)
export const sendSupportRequest = (id: string, body: {
  postingRevisionId: string; recipientId: string; aiRunId: string | null; message: string
}, key: string) => mutate<SupportRequest>(postingPath(id) + '/support-invitations', 'POST', body, key)

export function getReceivedSupportRequests(cursor?: string) {
  const query = new URLSearchParams({ box: 'RECEIVED' })
  if (cursor) query.set('cursor', cursor)
  return request<Page<SupportRequest>>('/members/me/support-invitations?' + query)
}

export const declineSupportRequest = (invitation: SupportRequest, key: string) =>
  mutate<SupportRequest>('/support-invitations/' + encodeURIComponent(invitation.invitationId) + '/decline', 'POST', {
    expectedVersion: invitation.rowVersion,
  }, key)

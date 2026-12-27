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
  relatedProjectCount?: number | null
  citedExperiences?: { sourceId: string; title: string; descriptions: string[] }[]
  recommendationSource?: 'AI' | 'PROFILE'
  matchPercent?: number
  matchedKeywords?: string[]
  keywordCount?: number
  matchedItemIds: string[]
  unverifiedItemIds: string[]
  supportRequest?: Pick<SupportRequest, 'invitationId' | 'status'> | null
  application?: { applicationId: string; status: string } | null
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
  senderId: string
  recipientId: string
  recipientNickname?: string | null
  message: string
  expiresAt: string
  responseHours?: number
  status: string
  rowVersion: number
}

export const supportRequestLabels: Record<string, string> = {
  PENDING: '응답 대기', APPLIED: '지원 완료', DECLINED: '거절', CANCELED: '취소', EXPIRED: '기한 만료',
}

export const defaultResponseHours = 48
export function validResponseHours(hours: unknown): hours is number {
  return typeof hours === 'number' && Number.isInteger(hours) && hours >= 1 && hours <= 8760
}

export function canRequestCandidate(candidate: Candidate): boolean {
  const status = candidate.supportRequest?.status
  return !candidate.application && status !== 'PENDING' && status !== 'APPLIED'
}

const postingPath = (id: string) => '/postings/' + encodeURIComponent(id)
export const getRecommendation = (id: string) => request<Recommendation>(postingPath(id) + '/recommendations')
export const getRecommendationPolicy = () => request<Policy>('/ai-recommendation-policy')
export const startRecommendation = (id: string, expectedVersion: number, consentVersion: string, key: string) =>
  mutate<Pick<Job, 'aiRunId' | 'status'>>(postingPath(id) + '/recommendations', 'POST', {
    expectedVersion, consentVersion, allowAiUse: true,
  }, key)
export const sendSupportRequest = (id: string, body: {
  postingRevisionId: string; recipientId: string; aiRunId?: string; message: string; responseHours?: number
}, key: string) => mutate<SupportRequest>(postingPath(id) + '/support-invitations', 'POST', body, key)

export function getSupportRequests(box: 'RECEIVED' | 'SENT', cursor?: string, postingId?: string) {
  const query = new URLSearchParams({ box })
  if (cursor) query.set('cursor', cursor)
  if (postingId) query.set('postingId', postingId)
  return request<Page<SupportRequest>>('/members/me/support-invitations?' + query)
}

export const getSupportRequest = (id: string) =>
  request<SupportRequest>('/support-invitations/' + encodeURIComponent(id))

export const decideSupportRequest = (invitation: SupportRequest, action: 'decline' | 'cancel', key: string) =>
  mutate<SupportRequest>('/support-invitations/' + encodeURIComponent(invitation.invitationId) + '/' + action, 'POST', {
    expectedVersion: invitation.rowVersion,
  }, key)

export const adjustSupportRequest = (invitation: SupportRequest, responseHours: number, key: string) =>
  mutate<SupportRequest>('/support-invitations/' + encodeURIComponent(invitation.invitationId), 'PATCH', {
    expectedVersion: invitation.rowVersion, responseHours,
  }, key)

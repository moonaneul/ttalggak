import { mutate, request } from './session-api-client'
import type { Page } from './policy-api'

export const reportReasons = { SPAM: '스팸·광고', ABUSE: '부적절한 표현', PRIVACY: '개인정보 노출', OTHER: '그 밖의 사유' } as const
export const reportStatuses = { RECEIVED: '접수', REVIEWING: '검토 중', RESOLVED: '처리 완료' } as const
export type ReportReason = keyof typeof reportReasons
export type ReportStatus = keyof typeof reportStatuses
export type ReportKind = 'POSTING' | 'MEMBER' | 'REVIEW'
export const reportKinds: Record<ReportKind, string> = { POSTING: '공고', MEMBER: '회원', REVIEW: '후기' }
type Receipt = { reportId: string; status: ReportStatus }
export type AdminReport = Receipt & {
  createdAt: string; targetId: string; postingTitle: string | null; postingRevisionId: string | null;
  targetKind: ReportKind; targetLabel: string | null; reviewText: string | null; evidenceUrl: string | null
  reasonCode: ReportReason; description: string; resolution: 'GUIDANCE' | 'RESTRICTION' | null; resolutionReason: string | null
  restrictionTargetKind: 'MEMBER' | 'POSTING'; restrictionTargetId: string | null
  actions: { createdAt: string; targetKind: string; targetId: string; actionCode: string; reason: string }[]
}

export const reportPosting = (targetId: string, expectedPostingRevisionId: string, reasonCode: ReportReason, description: string, key: string, evidenceUrl?: string) =>
  mutate<Receipt>('/reports', 'POST', { targetKind: 'POSTING', targetId, expectedPostingRevisionId, reasonCode, description, evidenceUrl }, key)

export const reportMember = (targetId: string, reasonCode: ReportReason, description: string, key: string, evidenceUrl?: string) =>
  mutate<Receipt>('/reports', 'POST', { targetKind: 'MEMBER', targetId, reasonCode, description, evidenceUrl }, key)

export function adminReports(status: ReportStatus | '', cursor?: string, kind?: ReportKind | '') {
  const query = new URLSearchParams({ limit: '20' })
  if (status) query.set('status', status)
  if (kind) query.set('targetKind', kind)
  if (cursor) query.set('cursor', cursor)
  return request<Page<AdminReport>>('/admin/reports?' + query)
}

export const recordReportGuidance = (id: string, reason: string, key: string) =>
  mutate<Receipt>('/admin/reports/' + encodeURIComponent(id) + '/resolve', 'POST', { resolution: 'GUIDANCE', reason }, key)

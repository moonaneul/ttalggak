import { mutate, request } from './session-api-client'
import type { Page } from './policy-api'

export const reportReasons = { SPAM: '스팸·광고', ABUSE: '부적절한 표현', PRIVACY: '개인정보 노출', OTHER: '그 밖의 사유' } as const
export const reportStatuses = { RECEIVED: '접수', REVIEWING: '검토 중', RESOLVED: '처리 완료' } as const
export type ReportReason = keyof typeof reportReasons
export type ReportStatus = keyof typeof reportStatuses
type Receipt = { reportId: string; status: ReportStatus }
export type AdminReport = Receipt & {
  createdAt: string; targetId: string; postingTitle: string | null; postingRevisionId: string | null;
  reasonCode: ReportReason; description: string; resolution: 'GUIDANCE' | null; resolutionReason: string | null
}

export const reportPosting = (targetId: string, expectedPostingRevisionId: string, reasonCode: ReportReason, description: string, key: string) =>
  mutate<Receipt>('/reports', 'POST', { targetKind: 'POSTING', targetId, expectedPostingRevisionId, reasonCode, description }, key)

export function adminReports(status: ReportStatus | '', cursor?: string) {
  const query = new URLSearchParams({ limit: '20' })
  if (status) query.set('status', status)
  if (cursor) query.set('cursor', cursor)
  return request<Page<AdminReport>>('/admin/reports?' + query)
}

export const recordReportGuidance = (id: string, reason: string, key: string) =>
  mutate<Receipt>('/admin/reports/' + encodeURIComponent(id) + '/resolve', 'POST', { resolution: 'GUIDANCE', reason }, key)

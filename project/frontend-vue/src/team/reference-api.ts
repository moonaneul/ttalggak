import { publicGet } from './session-api-client'

export type ReferenceProject = {
  referenceProjectId: string
  recordKind: 'HISTORICAL_REFERENCE'
  title: string
  agencyName: string | null
  noticeNumber: string | null
  budgetAmountWon: string | null
  contractTotalWon?: string | null
  taxTreatment: 'INCLUDED' | 'EXCLUDED' | 'UNKNOWN' | null
  periodDays: number | null
  periodStartBasis: 'CONTRACT_DATE' | 'START_NOTICE' | 'FIXED_DATE' | 'UNKNOWN' | null
  periodStartDetail?: 'START_DATE' | null
  actualStartDate: string | null
  actualEndDate: string | null
  sourceName: string
  sourceUrl: string
  locator: string
}

export function referenceProjects(keyword: string, cursor?: string, limit = 12) {
  const query = new URLSearchParams({ limit: String(limit) })
  if (keyword) query.set('q', keyword)
  if (cursor) query.set('cursor', cursor)
  return publicGet<{ items: ReferenceProject[]; nextCursor: string | null }>('/reference-projects?' + query)
}

export const referenceProject = (id: string) => publicGet<ReferenceProject>('/reference-projects/' + encodeURIComponent(id))

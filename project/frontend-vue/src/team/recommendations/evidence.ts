import type { Candidate, Recommendation } from './matching-api'

export function visibleCandidates(result?: Recommendation): Candidate[] {
  const status = result?.job?.status
  if (!result || !['SUCCEEDED','FAILED'].includes(status ?? '')) return []
  const seen = new Set<string>()
  return result.developers.filter(row => {
    if (seen.has(row.memberId)) return false
    if (status === 'SUCCEEDED' ? row.recommendationSource !== 'AI'
      : row.recommendationSource !== 'PROFILE' || !row.matchedKeywords?.length) return false
    seen.add(row.memberId)
    return true
  }).slice(0,3)
}

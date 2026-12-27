export const briefKey = 'ddalkkak-stage-one-brief'

export interface ReviewBrief {
  title: string
  reason: string
  features: string[]
}

export function receiveReviewBrief(): ReviewBrief | null {
  try {
    const incoming = sessionStorage.getItem(briefKey)
    if (!incoming) return null
    sessionStorage.removeItem(briefKey)
    const parsed: unknown = JSON.parse(incoming)
    if (!parsed || typeof parsed !== 'object' || !('title' in parsed) || !('reason' in parsed) || !('features' in parsed)) return null
    if (typeof parsed.title !== 'string' || typeof parsed.reason !== 'string' || !Array.isArray(parsed.features)) return null
    return { title: parsed.title, reason: parsed.reason, features: parsed.features.filter((f): f is string => typeof f === 'string') }
  } catch {
    return null
  }
}

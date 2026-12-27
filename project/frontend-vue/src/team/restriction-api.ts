import { mutate, request } from './session-api-client'

export type RestrictionKind = 'MEMBER' | 'POSTING'
type RestrictionStatus = 'ACTIVE' | 'RESTRICTED'
export type RestrictionTarget = {
  targetKind: RestrictionKind; targetId: string; label: string;
  status: RestrictionStatus; postingStatus: string | null
}
type Result = { target: RestrictionTarget; pausedOrExpiredPostingCount: number }

export function restrictionTarget(targetKind: RestrictionKind, targetId: string) {
  return request<RestrictionTarget>('/admin/restrictions?' + new URLSearchParams({ targetKind, targetId }))
}

export function changeRestriction(target: RestrictionTarget, reason: string, key: string, reportId?: string) {
  return mutate<Result>('/admin/restrictions', 'POST', {
    targetKind: target.targetKind, targetId: target.targetId, expectedStatus: target.status,
    newStatus: target.status === 'RESTRICTED' ? 'ACTIVE' : 'RESTRICTED', reason, reportId,
  }, key)
}

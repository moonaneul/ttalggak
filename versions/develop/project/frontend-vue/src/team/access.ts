import type { Member } from './session-api-client'

export function canStartTrade(member: Member | null) {
  return member?.accountType === 'USER' && member.status === 'ACTIVE'
}

export function isOpenForRecruitment(posting: { status: string; recruitDeadline: string }) {
  return posting.status === 'OPEN' && Date.parse(posting.recruitDeadline) > Date.now()
}

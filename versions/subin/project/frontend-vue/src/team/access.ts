import type { Member } from './session-api-client'

export function canStartTrade(member: Member | null) {
  return member?.accountType === 'USER' && member.status === 'ACTIVE'
}

export function profilePublicationIssue(isPublic: boolean, skills: unknown[], experiences?: unknown[]) {
  if (!isPublic) return ''
  if (!skills.length && !experiences?.length)
    return '프로필을 공개하려면 기술과 작업 경험을 하나 이상 등록해 주세요. 먼저 공개를 끄고 소개를 저장한 뒤 프로젝트를 추가할 수 있어요.'
  if (!skills.length) return '프로필을 공개하려면 사용 기술을 하나 이상 선택해 주세요.'
  if (!experiences?.length) return '프로필을 공개하려면 작업 경험을 하나 이상 저장해 주세요. 공개를 끄고 소개를 저장한 뒤 프로젝트를 추가할 수 있어요.'
  return ''
}

export function isOpenForRecruitment(posting: { status: string; recruitDeadline: string }) {
  return posting.status === 'OPEN' && Date.parse(posting.recruitDeadline) > Date.now()
}

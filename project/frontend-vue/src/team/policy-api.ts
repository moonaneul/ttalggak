import { request, mutate } from './session-api-client'
import type { RequestItem } from './intake-api'
import type { ContractEntry, DashboardAction } from './change-api'
export type PostingItem = RequestItem & { itemId: string; itemKey: string }
export type Posting = { postingId: string; postingRevisionId: string; rowVersion: number; status: string; title: string; brief: string; ownerNickname: string; budgetMode: 'AMOUNT' | 'NEGOTIABLE'; budgetAmountWon: number | null; deadlineMode: 'DATE' | 'NEGOTIABLE'; desiredCompletionDate: string | null; recruitDeadline: string; items: PostingItem[] }
export type Summary = Pick<Posting, 'postingId' | 'postingRevisionId' | 'title' | 'status' | 'budgetMode' | 'budgetAmountWon' | 'deadlineMode' | 'desiredCompletionDate' | 'recruitDeadline'> & {
  applicantCount?: number
  ownerNickname?: string
}
export type Page<T> = { items: T[]; nextCursor: string | null }
export type HistoryEvent = { eventId: string; kind: string; occurredAt: string; sequenceNo: number | null; inspectionId?: string | null; note?: string | null }
export function projectHistory(workspace: string, cursor: string | null = null) {
  const query = new URLSearchParams({ limit: '10' })
  if (cursor) query.set('cursor', cursor)
  return request<Page<HistoryEvent>>('/workspaces/' + encodeURIComponent(workspace) + '/history?' + query)
}
export function shareProjectProgress(workspace: string, expectedRevisionId: string, note: string, key: string) {
  return mutate<{ eventId: string }>('/workspaces/' + encodeURIComponent(workspace) + '/progress',
    'POST', { expectedRevisionId, note }, key)
}
export type Notice = { id: string; eventKey: string; targetKind: string; targetId: string | null; createdAt: string; readAt: string | null }
export type Withdrawal = { canWithdraw: boolean; activeWorkspaces: { workspaceId: string; phase: string }[]; request: { requestedAt: string; completedAt: string | null } | null; nextAction: string }
export type Profile = { headline: string; bio: string; field: string; skills: { skillId: string; name: string }[]; matchingOptIn: boolean; isPublic: boolean; availableForNewWork: boolean; rowVersion: number }
export const ownPostings = (cursor?: string) => request<Page<Summary>>('/members/me/postings?limit=20' + (cursor ? '&cursor=' + encodeURIComponent(cursor) : ''))
export const postingDetail = (id: string) => request<Posting>('/postings/' + encodeURIComponent(id))
export const deletePosting = (posting: Posting, key: string) => mutate<{ outcome: 'DELETED' | 'CANCELED' }>('/postings/' + posting.postingId, 'DELETE', { expectedPostingVersion: posting.rowVersion, basePostingRevisionId: posting.postingRevisionId, confirmDeletion: true }, key)
type PostingContent = Pick<Posting, 'title' | 'brief' | 'budgetMode' | 'budgetAmountWon' | 'deadlineMode' | 'desiredCompletionDate'> & {
  items: Omit<PostingItem, 'itemId'>[]
}
type PostingRevision = { postingRevisionId: string; revisionNo: number; current: boolean; snapshot: Omit<PostingContent, 'items'> & { items: RequestItem[] } }
export function postingHistory(id: string, cursor?: string) {
  const query = new URLSearchParams({ limit: '10' })
  if (cursor) query.set('cursor', cursor)
  return request<Page<PostingRevision>>('/postings/' + encodeURIComponent(id) + '/revisions?' + query)
}
export const revisePosting = (posting: Posting, values: PostingContent, key: string) =>
  mutate<Posting>('/postings/' + posting.postingId + '/revisions', 'POST', {
    ...values, expectedPostingVersion: posting.rowVersion, basePostingRevisionId: posting.postingRevisionId,
  }, key)
export const reopenPosting = (posting: Posting, recruitDeadline: string, key: string) =>
  mutate<Posting>('/postings/' + encodeURIComponent(posting.postingId) + '/reopen', 'POST', {
    expectedPostingVersion: posting.rowVersion, basePostingRevisionId: posting.postingRevisionId, recruitDeadline,
  }, key)
export type NegotiationResult = {
  workspaceId: string
  phase: 'NEGOTIATION_CLOSED'
  stateEpoch: number
  postingStatus: 'OPEN' | 'EXPIRED' | 'PAUSED' | null
}
export const closeNegotiation = (id: string, expectedEpoch: number, reason: string, key: string) =>
  mutate<NegotiationResult>('/workspaces/' + encodeURIComponent(id) + '/negotiation-close',
    'POST', { reason, expectedEpoch }, key)
export type DashboardProject = {
  stateEpoch: number
  entryRoute: 'POSTING' | 'DIRECT_INVITATION'
  workspaceId: string
  title: string
  mySide: 'CLIENT' | 'DEVELOPER'
  phase: string
  archived: boolean
  counterpartId: string
  counterpartNickname: string
  currentRevisionId: string | null
  contractVersion: number | null
  agreedAmountWon: number | null
  durationDays: number | null
  nextAction: DashboardAction | null
  contractEntry?: ContractEntry | null
}
export function negotiationLink(project: Pick<DashboardProject, 'entryRoute' | 'mySide'>) {
  const client = project.mySide === 'CLIENT'
  if (project.entryRoute === 'DIRECT_INVITATION') {
    return client ? { to: '/invitations/sent', text: '보낸 초대 보기' } : { to: '/invitations/received', text: '받은 초대 보기' }
  }
  return client ? { to: '/postings', text: '내 공고 보기' } : { to: '/applications', text: '내 지원 보기' }
}
export function myProjects(archived: boolean, cursor?: string | null, side = 'ALL', phase = 'ALL') {
  const query = new URLSearchParams({ limit: '20', side, phase, archive: archived ? 'ONLY' : 'EXCLUDE' })
  if (cursor) query.set('cursor', cursor)
  return request<Page<DashboardProject>>('/members/me/workspaces?' + query)
}
export async function myProject(workspaceId: string): Promise<DashboardProject | undefined> {
  const query = new URLSearchParams({ workspaceId, archive: 'ALL', limit: '1' })
  const page = await request<Page<DashboardProject>>('/members/me/workspaces?' + query)
  return page.items.find(project => project.workspaceId === workspaceId)
}
export const setProjectArchive = (id: string, archived: boolean) =>
  mutate<{ workspaceId: string; archived: boolean }>('/workspaces/' + encodeURIComponent(id) + '/my-archive', 'PUT', { archived })
type NotificationsPage = Page<Notice> & { batchReadLimit?: number }
export const notifications = (cursor?: string) => request<NotificationsPage>('/notifications?limit=20' + (cursor ? '&cursor=' + encodeURIComponent(cursor) : ''))
type ReadResult = { read: boolean; unreadCount?: number }
export const notificationCount = () => request<{ unreadCount: number } | NotificationsPage>('/notifications?countOnly=true&limit=50')
export const readNotification = (id: string) => mutate<ReadResult>('/notifications/' + id + '/read', 'POST')
export const readNotifications = (notificationIds: string[]) =>
  mutate<ReadResult>('/notifications/read', 'POST', { notificationIds })
export const withdrawalPreview = () => request<Withdrawal>('/members/me/withdrawal')
export const requestWithdrawal = () => mutate<Withdrawal>('/members/me/withdrawal-requests', 'POST', { confirmWithdrawal: true })
export const withdraw = () => mutate('/members/me', 'DELETE', { confirmWithdrawal: true })
export const updateNickname = (nickname: string, expectedNickname: string, key: string) => mutate('/members/me', 'PUT', { nickname, expectedNickname }, key)
export const localSecurity = () => request<{ passwordChangeAvailable: boolean }>('/members/me/security')
export const changePassword = (currentPassword: string, newPassword: string) => mutate('/members/me/password', 'PUT', { currentPassword, newPassword })
export const profile = () => request<Profile | null>('/members/me/profile')
export const saveProfile = (input: unknown, key: string) => mutate<Profile>('/members/me/profile', 'PUT', input, key)
export const profilePolicy = () => request<{ version: string; publicNotice: string; recommendationNotice: string }>('/developer-profile-policy')
export const errorMessage = (error: unknown) => error instanceof Error ? error.message : '요청을 처리하지 못했어요. 잠시 후 다시 시도해 주세요.'
export const phaseName = (phase: string) => ({ NEGOTIATING: '계약 협의 중', DEVELOPING: '개발 진행 중', REVIEWING: '검수 중', REVIEW_ACCEPTED: '정산 진행 중', CLOSED_NORMAL: '완료', CLOSED_EARLY: '종료', NEGOTIATION_CLOSED: '협의 종료' } as Record<string, string>)[phase] ?? '진행 상태 확인 필요'
export const postingState = (state: string) => ({ OPEN: '모집 중', CANCELED: '모집 취소', EXPIRED: '모집 마감', MATCHED: '모집 완료', PAUSED: '모집 일시중지', DRAFT: '작성 중' } as Record<string, string>)[state] ?? '상태 확인 필요'

export const tagNames: Record<string, string> = {
  CLEAR: '설명이 명확해요', RESPONSIVE: '답변이 빨라요', PUNCTUAL: '일정을 잘 지켜요',
  THOROUGH: '꼼꼼해요', RESPECTFUL: '서로 존중해요',
}
type FeedbackText = { rating?: number | null; body: string; tags: string[] }
export type FeedbackInput = FeedbackText & { confirmProfileSharing: true }
type FeedbackEntry = FeedbackText & { submittedAt: string }
export type FeedbackView = { ratingAvailable?: boolean; mine: FeedbackEntry | null; received: FeedbackEntry | null; reported: boolean }
const feedbackPath = (workspace: string) => '/workspaces/' + encodeURIComponent(workspace) + '/feedback'
export const readFeedback = (workspace: string) => request<FeedbackView>(feedbackPath(workspace))
export const submitFeedback = (workspace: string, input: FeedbackInput, key: string) =>
  mutate<FeedbackView>(feedbackPath(workspace), 'POST', input, key)
export const reportFeedback = (workspace: string, reason: string, key: string, evidenceUrl?: string) =>
  mutate<FeedbackView>(feedbackPath(workspace) + '/report', 'POST', { reason, evidenceUrl }, key)

export type PublishedFeedback = FeedbackText & { feedbackId: string; hidden?: boolean }
export type FeedbackProfile = Page<PublishedFeedback> & { demoReviews?: { rating:number; body:string }[]; averageRating?: number | null; ratingCount?: number; canHide?: boolean; headline: string; bio: string }
const profileFeedbackPath = (member: string) => '/developer-profiles/' + encodeURIComponent(member) + '/feedback'
export const profileFeedback = (member: string, cursor?: string | null) =>
  request<FeedbackProfile>(profileFeedbackPath(member) + '?limit=10' + (cursor ? '&cursor=' + encodeURIComponent(cursor) : ''))
export const reportProfileFeedback = (member: string, id: string, reason: string, key: string, evidenceUrl?: string) =>
  mutate<boolean>(profileFeedbackPath(member) + '/' + encodeURIComponent(id) + '/report', 'POST', { reason, evidenceUrl }, key)
export const setFeedbackHidden = (member: string, id: string, hidden: boolean, key: string) =>
  mutate<boolean>(profileFeedbackPath(member) + '/' + encodeURIComponent(id) + '/visibility', 'POST', { hidden }, key)

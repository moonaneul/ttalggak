type MenuGroup = 'common' | 'client' | 'developer'

export const menuGroups: { id: MenuGroup; title: string }[] = [
  { id: 'common', title: '공통' },
  { id: 'client', title: '의뢰 업무' },
  { id: 'developer', title: '개발 업무' },
]

export const teamMenu = {
  home: { group: 'common', title: '홈' },
  'my-work': { group: 'common', title: '내 작업' },
  dashboard: { group: 'common', title: '내 대시보드' },
  mypage: { group: 'common', title: '내 할 일' },
  'my-projects': { group: 'common', title: '내 프로젝트' },
  notifications: { group: 'common', title: '알림' },
  account: { group: 'common', title: '회원정보' },
  intake: { group: 'client', title: '의뢰 작성' },
  postings: { group: 'client', title: '내 공고' },
  'sent-invitations': { group: 'client', title: '보낸 초대' },
  recruitment: { group: 'developer', title: '공고 탐색' },
  applications: { group: 'developer', title: '내 지원' },
  'support-requests': { group: 'developer', title: '받은 지원 요청' },
  'received-invitations': { group: 'developer', title: '받은 직접 초대' },
  'developer-directory': { group: 'developer', title: '개발자 탐색' },
  profile: { group: 'developer', title: '개발자 프로필' },
} satisfies Record<string, { group: MenuGroup; title: string }>

export type TeamMenuItem = keyof typeof teamMenu

import type { RouteLocationRaw } from 'vue-router'
import type { ContractEntry, DashboardAction, Project, TaskGroup } from './change-api'
import { negotiationLink, type HistoryEvent } from './policy-api'

const recordId = /^[1-9][0-9]{0,18}$/

function initialContractRoute(workspace: string, entry?: ContractEntry | null, action?: DashboardAction | null): RouteLocationRaw | undefined {
  if (!entry || !recordId.test(workspace) || !recordId.test(entry.sourceId)) return
  const names = { DIRECT_INVITATION: 'initial-contract', POSTING: 'selected-contract' }
  const name = names[entry.route]
  if (!name) return
  const query: Record<string, string> = { workspace }
  if (action?.code === 'REVIEW_CONTRACT' && action.targetType === 'PROPOSAL' && recordId.test(action.targetId)) {
    query.proposal = action.targetId
  }
  return { name, params: { id: entry.sourceId }, query }
}

function negotiatingProjectLink(project: Project) {
  const action = project.nextAction?.canAct ? project.nextAction : null
  const to = initialContractRoute(project.workspaceId, project.contractEntry, action)
  return to ? { to, text: '계약 협의 열기' } : negotiationLink(project)
}

export function projectLink(project: Project): { to: RouteLocationRaw; text: string } | undefined {
  if (project.phase === 'NEGOTIATION_CLOSED' && recordId.test(project.workspaceId)) {
    return { to: workspaceHistoryRoute(project.workspaceId), text: '협의 이력 보기' }
  }
  if (project.phase === 'CLOSED_EARLY' && recordId.test(project.workspaceId)) {
    return { to: { name: 'projects', query: { workspace: project.workspaceId, section: 'closure' } }, text: '중도 종료 기록 보기' }
  }
  if (project.archived) return
  if (project.phase === 'NEGOTIATING') return negotiatingProjectLink(project)
  if (project.currentRevisionId) {
    const action = project.nextAction?.canAct ? project.nextAction : null
    return {
      to: workspaceActionRoute(project.workspaceId, action),
      text: action?.code === 'VIEW_HISTORY' ? '프로젝트 이력 보기' : action ? '내 할 일 열기' : '프로젝트 열기',
    }
  }
}

export const workspaceHistoryRoute = (workspace: string): RouteLocationRaw =>
  ({ name: 'project-history', params: { workspaceId: workspace } })

export function historyRecordLink(workspace: string, event: HistoryEvent): { to: RouteLocationRaw; text: string } | undefined {
  if (!recordId.test(workspace)) return
  if (event.kind === 'PROJECT_CLOSED_EARLY') {
    return { to: { name: 'projects', query: { workspace, section: 'closure' } }, text: '중도 종료 기록 보기' }
  }
  if (event.kind === 'CONTRACT_CONFIRMED' || event.kind === 'CHANGE_CONFIRMED') {
    const version = event.sequenceNo
    if (version === null || !Number.isInteger(version) || version < 1 || version > 2147483647) return
    return { to: { name: 'contract-copy', params: { workspaceId: workspace, version } }, text: `확정 계약 v${version} 사본 보기` }
  }
  if (['INSPECTION_STARTED', 'CORRECTION_REQUESTED', 'INSPECTION_ACCEPTED'].includes(event.kind)
      && event.inspectionId && recordId.test(event.inspectionId)) {
    return {
      to: { name: 'projects', query: { workspace, inspection: event.inspectionId } },
      text: '이 검수 기록 보기',
    }
  }
}

export function workspaceActionRoute(workspace: string, action?: DashboardAction | null): RouteLocationRaw {
  const query: Record<string, string> = { workspace }
  if (action && recordId.test(action.targetId)) {
    switch (action.targetType) {
      case 'PROPOSAL': query.proposal = action.targetId; break
      case 'WORK_REQUEST': query.request = action.targetId; break
      case 'INSPECTION': query.inspection = action.targetId; break
      case 'INSPECTION_HELP': query.section = 'review'; query.help = action.targetId; break
      case 'DELIVERY': query.section = 'delivery'; break
      case 'SETTLEMENT': query.section = 'settlement'; break
      case 'COMPLETION': query.section = 'completion'; break
      case 'WORKSPACE':
        if (action.code === 'START_SETTLEMENT') query.section = 'settlement'
        if (action.code === 'DEVELOP_AND_DELIVER' || action.code === 'REDELIVER') query.section = 'delivery'
        break
    }
  }
  return { name: 'projects', query }
}

export function taskRoute(group: TaskGroup, action: DashboardAction, project?: Project): RouteLocationRaw | undefined {
  if (!action.canAct || !recordId.test(action.targetId)) return
  if (group.workspaceId) {
    return taskWorkspaceRoute(group, action, project)
  }
  switch (action.targetType) {
    case 'APPLICATION':
      if (group.scopeKind === 'APPLICATION' && group.mySide === 'DEVELOPER'
        && action.code === 'ANSWER_CLARIFICATION' && action.targetId === group.scopeId) {
        return { name: 'applications', query: { application: group.scopeId } }
      }
      return
    case 'POSTING':
      if (group.scopeKind === 'APPLICATION' && recordId.test(group.scopeId)) {
        return { name: 'posting-applicants', params: { id: action.targetId }, query: { application: group.scopeId } }
      }
      return
    case 'DIRECT_INVITATION': return { name: 'intake', query: { invitation: action.targetId } }
    case 'SUPPORT_INVITATION': return { name: 'support-requests', query: { request: action.targetId } }
    case 'SELECTION_OFFER': return { name: 'applications', query: { offer: action.targetId } }
  }
}

function taskWorkspaceRoute(group: TaskGroup, action: DashboardAction, project?: Project): RouteLocationRaw | undefined {
  if (!group.workspaceId || !recordId.test(group.workspaceId)) return
  if (group.phase === 'NEGOTIATING') {
    return initialContractRoute(group.workspaceId, group.contractEntry, action)
      ?? (project ? negotiatingProjectLink(project).to : { name: 'my-projects', query: { phase: 'NEGOTIATING' } })
  }
  return workspaceActionRoute(group.workspaceId, action)
}

export function waitingTaskRoute(group: TaskGroup, action: DashboardAction): RouteLocationRaw | undefined {
  if (action.canAct || !recordId.test(action.targetId)) return
  if (group.workspaceId) return taskWorkspaceRoute(group, action)
  switch (group.scopeKind) {
    case 'APPLICATION':
      if (group.mySide === 'DEVELOPER' && recordId.test(group.scopeId)) {
        return { name: 'applications', query: { application: group.scopeId } }
      }
      break
    case 'DIRECT_INVITATION':
      if (group.mySide === 'CLIENT' && action.targetType === 'DIRECT_INVITATION') {
        return { name: 'intake', query: { box: 'sent', invitation: action.targetId } }
      }
      break
    case 'SUPPORT_INVITATION':
      if (group.mySide === 'CLIENT' && action.targetType === 'SUPPORT_INVITATION') {
        return { name: 'support-requests', query: { box: 'sent', request: action.targetId } }
      }
      break
    case 'SELECTION_OFFER':
      if (group.mySide === 'CLIENT' && action.targetType === 'SELECTION_OFFER') {
        return { name: 'posting-applicants', query: { offer: action.targetId } }
      }
      break
  }
}

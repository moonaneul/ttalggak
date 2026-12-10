type Csrf = { headerName: string; token: string }
type Envelope<T> = { data: T; error?: { code: string; message?: string } }

export type Project = {
  workspaceId: string; title: string; mySide: string; currentRevisionId: string | null; archived: boolean
}
export type Agreement = {
  revisionId: string; versionNo: number; snapshotHash: string;
  contract: {
    items: { requirementId: string; name: string; description: string }[];
    criteria: { id: string; requirementId: string; expectedResult: string }[];
  }
}
export type ChangeRequest = {
  workRequestId: string; baseRevisionId: string; rowVersion: number; stateEpoch: number
}
export type Policy = { version: string; content: string }
export type DraftResult = {
  classification_candidate: 'IN_SCOPE_CORRECTION_CANDIDATE' | 'CONTRACT_CHANGE_CANDIDATE' | 'NEEDS_CLARIFICATION'
  explanation: string; questions: string[]; source_ids: string[]
}
export type Job = {
  aiRunId: string; status: 'PENDING' | 'RUNNING' | 'SUCCEEDED' | 'FAILED' | 'STALE'
  result: DraftResult | null; error: { code: string } | null
}

export class ApiError extends Error {
  constructor(public status: number, public code: string) { super(code) }
}

async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const response = await fetch('/api/v1' + path, { ...init, credentials: 'same-origin', cache: 'no-store' })
  const envelope = await response.json().catch(() => null) as Envelope<T> | null
  if (!response.ok || !envelope || !('data' in envelope)) {
    throw new ApiError(response.status, envelope?.error?.code ?? 'SERVICE_UNAVAILABLE')
  }
  return envelope.data
}

async function post<T>(path: string, body: unknown, key?: string) {
  const csrf = await api<Csrf>('/csrf')
  const headers: Record<string, string> = { 'Content-Type': 'application/json', [csrf.headerName]: csrf.token }
  if (key) headers['Idempotency-Key'] = key
  return api<T>(path, { method: 'POST', body: JSON.stringify(body), headers })
}

export const currentMember = () => api<{ nickname: string }>('/members/me')
export const login = (loginId: string, password: string) =>
  post<{ nickname: string }>('/sessions', { loginId, password })
export const projectList = (cursor?: string) =>
  api<{ items: Project[]; nextCursor: string | null }>(
    '/members/me/workspaces' + (cursor ? '?cursor=' + encodeURIComponent(cursor) : ''),
  )
export const currentProject = (id: string) => api<{ stateEpoch: number }>('/workspaces/' + id)
export const currentAgreement = (id: string) => api<Agreement>('/workspaces/' + id + '/agreement')
export const getPolicy = () => api<Policy>('/ai-change-policy')
export const registerRequest = (id: string, baseRevisionId: string, expectedEpoch: number,
  description: string, key: string) =>
  post<ChangeRequest>('/workspaces/' + id + '/work-requests', {
    baseRevisionId, expectedEpoch, description, desiredBy: null, targetRequirementIds: [],
  }, key)
export const startAnalysis = (request: ChangeRequest, consentVersion: string, key: string) =>
  post<Job>('/work-requests/' + request.workRequestId + '/analyses', {
    expectedVersion: request.rowVersion, expectedEpoch: request.stateEpoch,
    baseRevisionId: request.baseRevisionId, allowAiUse: true, consentVersion,
  }, key)
export const readAnalysis = (id: string, signal: AbortSignal) => api<Job>('/ai-runs/' + id, { signal })

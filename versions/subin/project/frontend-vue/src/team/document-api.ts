import { downloadBlob, mutate, request } from './session-api-client'

export type DocumentScope = 'workspace' | 'draft'
export type AttachedDocument = {
  documentId: string
  originalName: string
  mimeType: 'application/pdf' | 'text/plain'
  sizeBytes: number
  sha256: string
  uploadedAt: string
  owned: boolean
  shareEnabled: boolean
  ownerAiAllowed: boolean
  aiAllowed: boolean
}

type Page = { items: AttachedDocument[]; nextCursor: string | null }
type Condition = 'AMOUNT' | 'PERIOD'
export type DocumentCandidate = {
  kind: Condition | 'INCLUDED' | 'EXCLUDED' | 'DISCUSS'
  value: string
  cell: number
  quote: string
}
export type DocumentRow = { page: number; line: number; text: string; cells: string[]; candidates: DocumentCandidate[] }
export type Extraction = Pick<AttachedDocument, 'documentId' | 'originalName' | 'mimeType' | 'sha256'> & {
  rows: DocumentRow[]
  conflicts: Condition[]
  undecided: Condition[]
}

function collection(scope: DocumentScope, id: string) {
  return `/${scope === 'draft' ? 'drafts' : 'workspaces'}/${encodeURIComponent(id)}/documents`
}

export function listDocuments(scope: DocumentScope, id: string, cursor: string | null = null, signal?: AbortSignal) {
  return request<Page>(collection(scope, id) + (cursor ? '?cursor=' + encodeURIComponent(cursor) : ''), { signal })
}

export function canExtract(item: AttachedDocument) {
  return item.shareEnabled && item.aiAllowed && (!item.owned || item.ownerAiAllowed)
}

export function extractDocument(workspaceId: string, documentId: string, signal: AbortSignal) {
  return request<Extraction>(collection('workspace', workspaceId) + '/' + encodeURIComponent(documentId) + '/extraction', { signal })
}

export function uploadDocument(scope: DocumentScope, id: string, file: File, ownerAiAllowed: boolean, key: string) {
  const body = new FormData()
  body.set('file', file)
  body.set('ownerAiAllowed', String(ownerAiAllowed))
  return mutate<AttachedDocument>(collection(scope, id), 'POST', body, key)
}

export function shareDocument(documentId: string, workspaceId: string, shareEnabled: boolean, aiAllowed = false) {
  return mutate<AttachedDocument>(`/documents/${encodeURIComponent(documentId)}/grants/${encodeURIComponent(workspaceId)}`,
    'PUT', { shareEnabled, aiAllowed })
}

export function downloadDocument(documentId: string) {
  return downloadBlob(`/documents/${encodeURIComponent(documentId)}/content`)
}

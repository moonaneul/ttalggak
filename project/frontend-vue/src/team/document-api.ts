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

function collection(scope: DocumentScope, id: string) {
  return `/${scope === 'draft' ? 'drafts' : 'workspaces'}/${encodeURIComponent(id)}/documents`
}

export function listDocuments(scope: DocumentScope, id: string, cursor: string | null = null) {
  return request<Page>(collection(scope, id) + (cursor ? '?cursor=' + encodeURIComponent(cursor) : ''))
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

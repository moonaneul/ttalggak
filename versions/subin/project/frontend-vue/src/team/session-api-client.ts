export type Member = { memberId: string; loginId: string; nickname: string; accountType: string; status: string }
export type LogoutScope = 'CURRENT' | 'ALL'
type Mode = 'JWT' | 'COOKIE' | null
type Envelope<T> = { data: T; error?: { code: string; message?: string } }
// Keep codes for control flow, but never show an internal code or a stack trace as the message.
export function userMessage(value: unknown, status = 0) {
  const text = typeof value === 'string' ? value.trim() : ''
  if (status < 500 && /[가-힣]/u.test(text) && !/\b(?:[A-Z]+_){1,}[A-Z]+\b|\/api\/|Exception\b|<html\b/.test(text)) return text
  if (status === 401) return '로그인 정보를 확인한 뒤 다시 시도해 주세요.'
  if (status === 403) return '현재 계정으로는 이 작업을 할 수 없어요. 로그인한 계정을 확인해 주세요.'
  if (status === 404) return '요청한 내용을 찾을 수 없어요. 목록에서 다시 확인해 주세요.'
  if (status === 409) return '다른 변경 사항이 있어요. 최신 내용을 확인한 뒤 다시 시도해 주세요.'
  if (status === 400 || status === 422) return '입력한 내용과 필수 항목을 다시 확인해 주세요.'
  if (status === 429) return '요청이 많아 처리하지 못했어요. 잠시 후 다시 시도해 주세요.'
  return '처리 결과를 확인하지 못했어요. 연결 상태와 저장 여부를 확인한 뒤 다시 시도해 주세요.'
}
export class ApiError extends Error {
  constructor(public status: number, public code: string, message?: string) { super(userMessage(message, status)) }
}
let access: string | null = null
let expiresAt = 0
let identity: string | null = null
let mode: Mode = null
let generation = 0
let jwtAvailable = false
let refreshTask: Promise<Member> | null = null
let refreshAbort: AbortController | null = null
const listeners = new Set<(explicit: boolean) => void>()
const storageKey = 'ddalkkak-explicit-logout'
const channel = typeof BroadcastChannel !== 'undefined' ? new BroadcastChannel('ddalkkak-auth') : null
const signedOut = () => { try { return sessionStorage.getItem(storageKey) === 'yes' } catch { return false } }
const suppress = (value: boolean) => { try { value ? sessionStorage.setItem(storageKey, 'yes') : sessionStorage.removeItem(storageKey) } catch { /* private mode */ } }

export function onSessionCleared(listener: (explicit: boolean) => void) { listeners.add(listener); return () => listeners.delete(listener) }
export function clearSession(explicit = false) {
  generation++; refreshAbort?.abort(); refreshAbort = null; refreshTask = null
  access = null; expiresAt = 0; identity = null; mode = null
  if (explicit) suppress(true)
  for (const listener of listeners) listener(explicit)
}
channel?.addEventListener('message', event => {
  if (event.data === 'signed-out' || event.data === 'account-changed') clearSession(true)
})
function unchanged(expected: number) { if (expected !== generation) throw new ApiError(401, 'SESSION_CHANGED', '로그인 상태가 변경되었습니다. 다시 확인해 주세요.') }
function rawResponse(path: string, init: RequestInit = {}) {
  const timeout = AbortSignal.timeout(15000)
  const signal = init.signal ? AbortSignal.any([init.signal, timeout]) : timeout
  return fetch('/api/v1' + path, { ...init, signal, credentials: 'same-origin', cache: 'no-store' })
}
async function readEnvelope<T>(response: Response): Promise<T> {
  const envelope = await response.json().catch(() => null) as Envelope<T> | null
  if (!response.ok || !envelope || typeof envelope !== 'object' || !('data' in envelope)) throw new ApiError(response.status, envelope?.error?.code ?? 'SERVICE_UNAVAILABLE', envelope?.error?.message)
  return envelope.data
}
async function raw<T>(path: string, init: RequestInit = {}): Promise<T> {
  return readEnvelope<T>(await rawResponse(path, init))
}
async function csrf() {
  try { return await raw<{ headerName: string; token: string }>('/csrf') }
  catch (e) { if (e instanceof ApiError && e.status === 401) return raw<{ headerName: string; token: string }>('/csrf'); throw e }
}
async function cookieCommand<T>(path: string, method: string, body?: unknown, signal?: AbortSignal): Promise<T> {
  const token = await csrf()
  return raw<T>(path, { method, signal, headers: { 'Content-Type': 'application/json', [token.headerName]: token.token }, body: body === undefined ? undefined : JSON.stringify(body) })
}
async function refresh(): Promise<Member> {
  if (refreshTask) return refreshTask
  const expected = generation
  const controller = new AbortController(); refreshAbort = controller
  const operation = async () => {
    unchanged(expected)
    const issued = await cookieCommand<{ accessToken: string; expiresInSeconds: number }>('/token-sessions/refresh', 'POST', undefined, controller.signal)
    unchanged(expected)
    const member = await raw<Member>('/members/me', { headers: { Authorization: 'Bearer ' + issued.accessToken }, signal: controller.signal })
    unchanged(expected)
    if (identity !== null && identity !== member.memberId) { clearSession(true); throw new ApiError(401, 'SESSION_CHANGED', '다른 계정으로 로그인되었습니다. 작성 중인 내용을 다시 확인해 주세요.') }
    access = issued.accessToken; expiresAt = Date.now() + issued.expiresInSeconds * 1000; mode = 'JWT'; identity = member.memberId
    return member
  }
  const task = (async (): Promise<Member> => navigator.locks ? await navigator.locks.request('ddalkkak-refresh', operation) : await operation())()
  refreshTask = task
  try { return await task }
  catch (e) { if (generation === expected && mode === 'JWT') clearSession(); throw e }
  finally { if (refreshTask === task) { refreshTask = null; refreshAbort = null } }
}
export function beginSocialLogin() { suppress(false) }
export async function restoreSession(): Promise<Member | null> {
  if (signedOut()) return null
  const expected = generation
  try { jwtAvailable = (await raw<{ jwtAvailable: boolean }>('/auth-capabilities')).jwtAvailable }
  catch (e) { if (e instanceof ApiError && e.status === 401) jwtAvailable = (await raw<{ jwtAvailable: boolean }>('/auth-capabilities')).jwtAvailable; else throw e }
  unchanged(expected)
  // A completed OAuth login uses MemberSession even when password login uses JWT.
  try { const member = await raw<Member>('/members/me'); unchanged(expected); mode = 'COOKIE'; identity = member.memberId; return member }
  catch (e) { if (!(e instanceof ApiError && e.status === 401)) throw e }
  unchanged(expected)
  if (!jwtAvailable) return null
  try { return await refresh() } catch (e) { if (e instanceof ApiError && e.status === 401) return null; throw e }
}
export async function signIn(loginId: string, password: string): Promise<Member> {
  clearSession(); suppress(false)
  const expected = generation
  jwtAvailable = (await raw<{ jwtAvailable: boolean }>('/auth-capabilities')).jwtAvailable
  let member: Member
  if (jwtAvailable) {
    const issued = await cookieCommand<{ accessToken: string; expiresInSeconds: number }>('/token-sessions', 'POST', { loginId, password })
    unchanged(expected)
    access = issued.accessToken; expiresAt = Date.now() + issued.expiresInSeconds * 1000; mode = 'JWT'
    member = await raw<Member>('/members/me', { headers: { Authorization: 'Bearer ' + access } })
  } else { member = await cookieCommand<Member>('/sessions', 'POST', { loginId, password }); mode = 'COOKIE' }
  unchanged(expected); identity = member.memberId; channel?.postMessage('account-changed'); return member
}
async function authenticated<T>(path: string, init: RequestInit, send: (path: string, init: RequestInit) => Promise<T>, retry = true): Promise<T> {
  const expected = generation
  if (mode === null) throw new ApiError(401, 'AUTHENTICATION_REQUIRED', '로그인이 필요합니다.')
  if (mode === 'JWT' && expiresAt <= Date.now() + 3000) await refresh()
  unchanged(expected)
  const headers = new Headers(init.headers)
  if (access) headers.set('Authorization', 'Bearer ' + access)
  try { const result = await send(path, { ...init, headers }); unchanged(expected); return result }
  catch (e) {
    unchanged(expected)
    if (retry && mode === 'JWT' && e instanceof ApiError && e.status === 401 && e.code === 'AUTHENTICATION_REQUIRED') { await refresh(); unchanged(expected); return authenticated(path, init, send, false) }
    if (e instanceof ApiError && e.status === 401 && e.code === 'AUTHENTICATION_REQUIRED') clearSession()
    throw e
  }
}
export function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  return authenticated(path, init, raw<T>)
}
export function requestWithHeaders<T>(path: string) {
  return authenticated(path, {}, async (url, init) => {
    const response = await rawResponse(url, init)
    return { data: await readEnvelope<T>(response), headers: response.headers }
  })
}
export function downloadBlob(path: string): Promise<Blob> {
  return authenticated(path, {}, async (url, init) => {
    const response = await rawResponse(url, init)
    if (!response.ok) return readEnvelope<Blob>(response)
    if (!['application/pdf', 'text/plain'].includes(response.headers.get('Content-Type')?.split(';')[0].trim() ?? '')) {
      throw new ApiError(response.status, 'UNEXPECTED_DOCUMENT_RESPONSE', '첨부 파일을 내려받지 못했어요.')
    }
    return response.blob()
  })
}
export async function mutate<T>(path: string, method: string, body?: unknown, key?: string, version?: number): Promise<T> {
  const expected = generation
  const isForm = body instanceof FormData
  const headers: Record<string, string> = isForm ? {} : { 'Content-Type': 'application/json' }
  if (!access) { const token = await csrf(); headers[token.headerName] = token.token }
  unchanged(expected)
  if (version !== undefined) headers['If-Match'] = '"' + version + '"'
  if (key) headers['Idempotency-Key'] = key
  return request<T>(path, { method, headers, body: isForm ? body : body === undefined ? undefined : JSON.stringify(body) })
}
export async function signOut(scope: LogoutScope) {
  if (mode === 'JWT' && expiresAt <= Date.now()) await refresh()
  const token = access; const previousMode = mode
  clearSession(true)
  try {
    if (previousMode === 'JWT' && token) await raw('/token-sessions/current', { method: 'DELETE', headers: { 'Content-Type': 'application/json', Authorization: 'Bearer ' + token }, body: JSON.stringify({ scope }) })
    else await cookieCommand('/sessions/current?scope=' + scope, 'DELETE')
  } finally { channel?.postMessage('signed-out') }
}
export function finishAccountExit() { clearSession(true); channel?.postMessage('signed-out') }
export const publicGet = <T>(path: string) => raw<T>(path)
export const publicPost = <T>(path: string, body: unknown) => cookieCommand<T>(path, 'POST', body)

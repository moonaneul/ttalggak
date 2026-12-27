<script setup lang="ts">
import { displayName, displayText } from "../display-label"
import ResponseHoursField from '../ResponseHoursField.vue'
import { onMounted, onUnmounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { useAuthStore } from '../auth-store'
import { errorMessage, postingDetail, type Page } from '../policy-api'
import { ApiError } from '../session-api-client'
import { adjustSupportRequest, decideSupportRequest, getSupportRequests, getSupportRequest, supportRequestLabels, validResponseHours, type SupportRequest } from '../recommendations/matching-api'

const auth = useAuthStore()
const route = useRoute()
const recordId = (value: unknown) => typeof value === 'string' && /^[1-9][0-9]{0,18}$/.test(value) ? value : undefined
const requestId = recordId(route.query.request)
const postingId = recordId(route.query.posting)
const sent = route.query.box === 'sent'
const action = sent ? 'cancel' : 'decline'
const listQuery = { ...(sent ? { box: 'sent' } : {}), ...(postingId ? { posting: postingId } : {}) }
const rows = ref<SupportRequest[]>([])
const titles = ref<Record<string, string>>({})
const cursor = ref<string | null>(null)
const busy = ref(false)
const error = ref('')
const confirming = ref('')
const editing = ref('')
const hours = ref<number | null>(null)
const notice = ref('')
let adjustment: { signature: string; key: string } | undefined
const keys = new Map<string, string>()
const now = ref(Date.now())
let expiryTimer: number | undefined
const isPending = (row: SupportRequest, at = now.value) => row.status === 'PENDING' && Date.parse(row.expiresAt) > at

const pendingRefreshMs = 15_000
let refreshingExpiry = false
let retryExpiryAt = 0
let disposed = false

function updateExpiry() {
  window.clearTimeout(expiryTimer)
  now.value = Date.now()
  if (disposed || refreshingExpiry || document.hidden) return
  let next = Infinity
  for (const row of rows.value) {
    if (row.status !== 'PENDING') continue
    const deadline = Date.parse(row.expiresAt)
    next = Math.min(next, deadline <= now.value ? Math.max(now.value, retryExpiryAt) : deadline)
  }
  if (Number.isFinite(next)) {
    // A peer can shorten the deadline before our copy would otherwise expire.
    expiryTimer = window.setTimeout(refreshPendingRequests, Math.min(next - now.value, pendingRefreshMs))
  }
}

async function refreshPendingRequests() {
  if (disposed || refreshingExpiry || document.hidden) return
  now.value = Date.now()
  const pending = new Set(rows.value.filter(row => row.status === 'PENDING').map(row => row.invitationId))
  if (!pending.size) return
  refreshingExpiry = true
  try {
    const latest = new Map<string, SupportRequest>()
    if (requestId) {
      const row = await getSupportRequest(requestId)
      latest.set(row.invitationId, row)
    } else {
      let after: string | undefined
      // Fetch only as far as needed to find the pending requests already on screen.
      do {
        const page = await getSupportRequests(sent ? 'SENT' : 'RECEIVED', after, postingId)
        for (const row of page.items) {
          if (pending.delete(row.invitationId)) latest.set(row.invitationId, row)
        }
        after = page.nextCursor ?? undefined
      } while (after && pending.size && !disposed && !document.hidden)
    }
    if (!disposed) {
      rows.value = rows.value.map(row => {
        const updated = latest.get(row.invitationId)
        return updated && updated.rowVersion > row.rowVersion ? updated : row
      })
    }
  } catch {
    // Keep the last successful response and retry using the same expiry timer.
  } finally {
    retryExpiryAt = Date.now() + 5000
    refreshingExpiry = false
    updateExpiry()
  }
}

function visibilityChanged() {
  window.clearTimeout(expiryTimer)
  if (!document.hidden) void refreshPendingRequests()
}

watch(rows, updateExpiry)

async function run(work: () => Promise<void>) {
  if (busy.value) return
  busy.value = true
  error.value = notice.value = ''
  try { await work() } catch (cause) { error.value = errorMessage(cause) }
  finally { busy.value = false }
}
function load(more = false) {
  confirming.value = editing.value = ''
  return run(async () => {
    let page: Page<SupportRequest>
    if (requestId) {
      rows.value = []
      const request = await getSupportRequest(requestId)
      const participant = sent ? request.senderId : request.recipientId
      if (participant !== auth.member?.memberId || (postingId && request.postingId !== postingId)) {
        error.value = '이 지원 요청을 열 수 없어요.'
        return
      }
      page = { items: [request], nextCursor: null }
    } else {
      page = await getSupportRequests(sent ? 'SENT' : 'RECEIVED', more ? cursor.value ?? undefined : undefined, postingId)
    }
    const items = postingId ? page.items.filter(row => row.postingId === postingId) : page.items
    const ids = new Set(items.map(row => row.postingId).filter(id => !titles.value[id]))
    await Promise.all([...ids].map(async id => {
      try { titles.value[id] = (await postingDetail(id)).title }
      catch (cause) {
        if (!(cause instanceof ApiError && cause.code === 'RESOURCE_NOT_FOUND')) throw cause
      }
    }))
    rows.value = more ? [...rows.value, ...items] : items
    cursor.value = page.nextCursor
  })
}
function decide(row: SupportRequest) {
  if (!isPending(row, Date.now())) return
  return run(async () => {
    const signature = row.invitationId + '/' + row.rowVersion
    const key = keys.get(signature) ?? crypto.randomUUID()
    keys.set(signature, key)
    const updated = await decideSupportRequest(row, action, key)
    rows.value = rows.value.map(item => item.invitationId === updated.invitationId ? updated : item)
    keys.delete(signature)
    confirming.value = ''
  })
}
function editDeadline(row: SupportRequest) {
  confirming.value = ''
  editing.value = row.invitationId
  hours.value = row.responseHours ?? null
}

function saveDeadline(row: SupportRequest) {
  const responseHours = hours.value
  if (!sent || !isPending(row, Date.now()) || !validResponseHours(responseHours)) return
  const signature = [row.invitationId, row.rowVersion, responseHours].join('/')
  if (adjustment?.signature !== signature) adjustment = { signature, key: crypto.randomUUID() }
  const key = adjustment.key
  return run(async () => {
    const updated = await adjustSupportRequest(row, responseHours, key)
    rows.value = rows.value.map(item => item.invitationId === updated.invitationId ? updated : item)
    editing.value = ''
    adjustment = undefined
    notice.value = '응답 기한을 변경했어요.'
  })
}

onMounted(() => {
  document.addEventListener('visibilitychange', visibilityChanged)
  void load()
})
onUnmounted(() => {
  disposed = true
  document.removeEventListener('visibilitychange', visibilityChanged)
  window.clearTimeout(expiryTimer)
})
</script>

<template>
  <header class="page-head">
    <h1>{{ sent ? '보낸 지원 요청' : '받은 지원 요청' }}</h1>
    <div class="actions">
      <RouterLink v-if="requestId" :to="{ name: 'support-requests', query: listQuery }" class="text-link">요청 목록</RouterLink>
      <RouterLink v-else-if="sent && postingId" :to="{ name: 'postings' }" class="text-link">내 공고</RouterLink>
      <button :disabled="busy" @click="load()">새로고침</button>
    </div>
  </header>
  <p v-if="notice" class="message" role="status">{{ notice }}</p>
  <p v-if="error" class="error" role="alert">{{ error }}</p>
  <p v-if="busy" role="status">지원 요청을 불러오는 중…</p>
  <section v-if="!busy && !error && !rows.length" class="panel empty">
    <h2>{{ sent ? '보낸 지원 요청이 없어요' : '받은 지원 요청이 없어요' }}</h2>
    <RouterLink v-if="!sent" :to="{ name: 'recruitment' }" class="text-link">공고 탐색</RouterLink>
  </section>
  <div class="card-grid">
    <article v-for="row in rows" :key="row.invitationId" class="panel fields">
      <span class="badge" :data-state="row.status">{{ row.status === 'PENDING' && !isPending(row) ? '기한 확인 중' : supportRequestLabels[row.status] ?? row.status }}</span>
      <h2>{{ displayText(titles[row.postingId] ?? '공고 #' + row.postingId) }}</h2>
      <p v-if="sent" class="muted">받는 개발자 {{ displayName(row.recipientNickname || '#' + row.recipientId) }}</p>
      <p>{{ row.message }}</p>
      <p class="muted">응답 기한 {{ new Date(row.expiresAt).toLocaleString('ko-KR', { timeZone: 'Asia/Seoul' }) }}</p>
      <div class="actions">
        <RouterLink v-if="sent && row.status === 'APPLIED'" :to="{ name: 'posting-applicants', params: { id: row.postingId } }" class="text-link">이 공고의 지원자 확인</RouterLink>
        <RouterLink v-else-if="!sent && titles[row.postingId]" :to="{ name: 'recruitment', query: { posting: row.postingId, ...(isPending(row) ? { request: row.invitationId } : {}) } }" class="button-link" :class="{ primary: isPending(row) }">{{ isPending(row) ? '공고 확인 후 지원' : '공고 보기' }}</RouterLink>
        <template v-if="isPending(row)">
          <template v-if="confirming === row.invitationId">
            <button type="button" class="danger-outline" :disabled="busy" @click="decide(row)">{{ sent ? '지원 요청 취소하기' : '지원 요청 거절하기' }}</button>
            <button type="button" :disabled="busy" @click="confirming = ''">닫기</button>
          </template>
          <template v-else-if="editing !== row.invitationId">
            <button v-if="sent" type="button" :disabled="busy" @click="editDeadline(row)">응답 기한 변경</button>
            <button type="button" :disabled="busy" @click="confirming = row.invitationId; editing = ''">{{ sent ? '요청 취소' : '거절' }}</button>
          </template>
        </template>
      </div>
      <form v-if="editing === row.invitationId && isPending(row)" class="fields" @submit.prevent="saveDeadline(row)">
        <ResponseHoursField v-model="hours" :disabled="busy" editing />
        <div class="actions">
          <button class="primary" :disabled="busy || !validResponseHours(hours)">변경 저장</button>
          <button type="button" :disabled="busy" @click="editing = ''">닫기</button>
        </div>
      </form>
    </article>
  </div>
  <button v-if="cursor" :disabled="busy" @click="load(true)">지원 요청 더 보기</button>
</template>

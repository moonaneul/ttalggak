<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import { useAuthStore } from '../auth-store'
import { canStartTrade } from '../access'
import { errorMessage, postingDetail, type Page } from '../policy-api'
import { ApiError } from '../session-api-client'
import { adjustSupportRequest, decideSupportRequest, getSupportRequests, getSupportRequest, supportRequestLabels, type SupportRequest } from '../recommendations/matching-api'

const auth = useAuthStore()
const route = useRoute()
const recordId = (value: unknown) => typeof value === 'string' && /^[1-9][0-9]{0,18}$/.test(value) ? value : undefined
const requestId = recordId(route.query.request)
const postingId = recordId(route.query.posting)
const sent = route.query.box === 'sent'
const action = sent ? 'cancel' : 'decline'
const listQuery = { ...(sent ? { box: 'sent' } : {}), ...(postingId ? { posting: postingId } : {}) }
const rows = ref<SupportRequest[]>([])
const createdAt = ref<string | null>(null)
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
const isPending = (row: SupportRequest) => row.status === 'PENDING' && Date.parse(row.expiresAt) > Date.now()

async function run(work: () => Promise<void>) {
  if (busy.value) return
  busy.value = true
  error.value = notice.value = ''
  try { await work() } catch (cause) { error.value = errorMessage(cause) }
  finally { busy.value = false }
}
function load(more = false) {
  if (busy.value) return
  confirming.value = editing.value = ''
  if (!more) {
    rows.value = []
    createdAt.value = null
    titles.value = {}
    cursor.value = null
  }
  return run(async () => {
    let page: Page<SupportRequest>
    if (requestId) {
      const { request, createdAt: stamp } = await getSupportRequest(requestId)
      const participant = sent ? request.senderId : request.recipientId
      if (request.invitationId !== requestId || participant !== auth.member?.memberId || (postingId && request.postingId !== postingId)) {
        error.value = '이 지원 요청을 열 수 없어요.'
        return
      }
      createdAt.value = stamp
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
  if (!isPending(row)) return
  return run(async () => {
    const signature = row.invitationId + '/' + row.rowVersion
    const key = keys.get(signature) ?? crypto.randomUUID()
    keys.set(signature, key)
    const updated = await decideSupportRequest(row, action, key)
    rows.value = rows.value.map(item => item.invitationId === updated.invitationId ? updated : item)
    keys.delete(signature)
    confirming.value = ''
    notice.value = sent ? '지원 요청을 취소했어요.' : '지원 요청을 거절했어요.'
  })
}
function editDeadline(row: SupportRequest) {
  confirming.value = ''
  editing.value = row.invitationId
  hours.value = row.responseHours ?? null
}

function saveDeadline(row: SupportRequest) {
  const responseHours = hours.value
  if (!sent || !isPending(row) || typeof responseHours !== 'number' || !Number.isInteger(responseHours) || responseHours < 1 || responseHours > 8760) return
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

onMounted(() => load())
</script>

<template>
  <header class="page-head">
    <div>
      <h1>{{ sent ? '보낸 지원 요청' : '받은 지원 요청' }}</h1>
      <p class="muted">{{ sent ? '개발자의 응답과 지원 여부를 확인하세요.' : '의뢰인이 보낸 공고를 확인하고 지원 여부를 정하세요.' }}</p>
    </div>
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
      <span class="badge" :data-state="row.status === 'PENDING' && !isPending(row) ? 'EXPIRED' : row.status">{{ row.status === 'PENDING' && !isPending(row) ? supportRequestLabels.EXPIRED : supportRequestLabels[row.status] ?? '상태 확인 필요' }}</span>
      <h2>{{ titles[row.postingId] ?? '현재 열 수 없는 공고' }}</h2>
      <p v-if="sent && row.recipientNickname" class="muted">받는 개발자 · {{ row.recipientNickname }}</p>
      <p>{{ row.message }}</p>
      <p v-if="requestId && createdAt" class="muted">발송 시각 <time :datetime="createdAt">{{ new Date(createdAt).toLocaleString('ko-KR', { timeZone: 'Asia/Seoul' }) }}</time> (한국 시간)</p>
      <p v-else-if="requestId" class="muted">발송 시각을 확인하지 못했어요. 새로고침해 주세요.</p>
      <RouterLink v-else :to="{ name: 'support-requests', query: { ...listQuery, request: row.invitationId } }" class="text-link">발송 시각 확인</RouterLink>
      <p class="muted">응답 기한 {{ new Date(row.expiresAt).toLocaleString('ko-KR', { timeZone: 'Asia/Seoul' }) }} (한국 시간)</p>
      <small v-if="row.responseHours">설정한 응답 시간은 {{ row.responseHours }}시간이에요. 모집이 먼저 끝나면 요청도 마감돼요.</small>
      <small v-if="isPending(row)">아직 지원서가 제출되지 않았어요. 지원 후 선정과 계약은 별도로 진행해요.</small>
      <div class="actions">
        <RouterLink v-if="sent && titles[row.postingId] && row.status === 'APPLIED'" :to="{ name: 'posting-applicants', params: { id: row.postingId } }" class="text-link">이 공고의 지원자 확인</RouterLink>
        <RouterLink v-else-if="!sent && titles[row.postingId] && isPending(row) && canStartTrade(auth.member)"
          :to="{ name: 'recruitment', query: { posting: row.postingId, request: row.invitationId } }" class="button-link primary">공고 확인 후 지원</RouterLink>
        <RouterLink v-else-if="!sent && titles[row.postingId]" :to="{ name: 'posting-detail', params: { id: row.postingId }, query: { from: 'requests' } }" class="button-link">공고 보기</RouterLink>
        <template v-if="titles[row.postingId] && isPending(row)">
          <template v-if="confirming === row.invitationId">
            <button type="button" class="danger-outline" :disabled="busy" @click="decide(row)">{{ sent ? '지원 요청 취소하기' : '지원 요청 거절하기' }}</button>
            <button type="button" :disabled="busy" @click="confirming = ''">닫기</button>
          </template>
          <template v-else-if="editing !== row.invitationId">
            <button v-if="sent && canStartTrade(auth.member)" type="button" :disabled="busy" @click="editDeadline(row)">응답 기한 변경</button>
            <button type="button" :disabled="busy" @click="confirming = row.invitationId; editing = ''">{{ sent ? '요청 취소' : '거절' }}</button>
          </template>
        </template>
      </div>
      <form v-if="editing === row.invitationId && isPending(row)" class="fields" @submit.prevent="saveDeadline(row)">
        <label>지금부터 응답까지 허용할 시간<input v-model.number="hours" type="number" required min="1" max="8760" step="1" :disabled="busy"></label>
        <small>시간 단위로 입력하세요. 공고 마감까지만 응답을 받을 수 있어요.</small>
        <div class="actions">
          <button class="primary" :disabled="busy">변경 저장</button>
          <button type="button" :disabled="busy" @click="editing = ''">닫기</button>
        </div>
      </form>
    </article>
  </div>
  <button v-if="cursor" :disabled="busy" @click="load(true)">지원 요청 더 보기</button>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { errorMessage, postingDetail } from '../policy-api'
import { ApiError } from '../session-api-client'
import { declineSupportRequest, getReceivedSupportRequests, type SupportRequest } from '../recommendations/matching-api'

const rows = ref<SupportRequest[]>([])
const titles = ref<Record<string, string>>({})
const cursor = ref<string | null>(null)
const busy = ref(false)
const error = ref('')
const confirming = ref('')
const keys = new Map<string, string>()
const labels: Record<string, string> = { PENDING: '응답 대기', APPLIED: '지원 완료', DECLINED: '거절', CANCELED: '취소', EXPIRED: '기한 만료' }
const isPending = (row: SupportRequest) => row.status === 'PENDING' && Date.parse(row.expiresAt) > Date.now()

async function run(work: () => Promise<void>) {
  if (busy.value) return
  busy.value = true
  error.value = ''
  try { await work() } catch (cause) { error.value = errorMessage(cause) }
  finally { busy.value = false }
}
function load(more = false) {
  confirming.value = ''
  return run(async () => {
    const page = await getReceivedSupportRequests(more ? cursor.value ?? undefined : undefined)
    const ids = new Set(page.items.map(row => row.postingId).filter(id => !titles.value[id]))
    await Promise.all([...ids].map(async id => {
      try { titles.value[id] = (await postingDetail(id)).title }
      catch (cause) {
        if (!(cause instanceof ApiError && cause.code === 'RESOURCE_NOT_FOUND')) throw cause
      }
    }))
    rows.value = more ? [...rows.value, ...page.items] : page.items
    cursor.value = page.nextCursor
  })
}
function decline(row: SupportRequest) {
  if (!isPending(row)) return
  return run(async () => {
    const signature = row.invitationId + '/' + row.rowVersion
    const key = keys.get(signature) ?? crypto.randomUUID()
    keys.set(signature, key)
    const updated = await declineSupportRequest(row, key)
    rows.value = rows.value.map(item => item.invitationId === updated.invitationId ? updated : item)
    keys.delete(signature)
    confirming.value = ''
  })
}
onMounted(() => load())
</script>

<template>
  <header class="page-head"><div><h1>받은 지원 요청</h1><p class="muted">의뢰인이 보낸 공고를 확인하고 지원 여부를 정하세요.</p></div><button :disabled="busy" @click="load()">새로고침</button></header>
  <p v-if="error" class="error" role="alert">{{ error }}</p>
  <p v-if="busy" role="status">지원 요청을 불러오는 중…</p>
  <section v-if="!busy && !error && !rows.length" class="panel empty"><h2>받은 지원 요청이 없어요</h2><RouterLink :to="{ name: 'recruitment' }" class="text-link">공고 탐색</RouterLink></section>
  <div class="card-grid">
    <article v-for="row in rows" :key="row.invitationId" class="panel">
      <span class="badge">{{ row.status === 'PENDING' && !isPending(row) ? '기한 만료' : labels[row.status] ?? row.status }}</span>
      <h2>{{ titles[row.postingId] ?? '공고 #' + row.postingId }}</h2>
      <p>{{ row.message }}</p>
      <p class="muted">응답 기한 {{ new Date(row.expiresAt).toLocaleString('ko-KR', { timeZone: 'Asia/Seoul' }) }}</p>
      <div class="actions">
        <RouterLink v-if="titles[row.postingId]" :to="{ name: 'recruitment', query: { posting: row.postingId, ...(isPending(row) ? { request: row.invitationId } : {}) } }" class="text-link">{{ isPending(row) ? '공고 확인 후 지원' : '공고 보기' }}</RouterLink>
        <template v-if="isPending(row)">
          <template v-if="confirming === row.invitationId">
            <button type="button" class="danger-outline" :disabled="busy" @click="decline(row)">지원 요청 거절하기</button>
            <button type="button" :disabled="busy" @click="confirming = ''">취소</button>
          </template>
          <button v-else type="button" :disabled="busy" @click="confirming = row.invitationId">거절</button>
        </template>
      </div>
    </article>
  </div>
  <button v-if="cursor" :disabled="busy" @click="load(true)">지원 요청 더 보기</button>
</template>

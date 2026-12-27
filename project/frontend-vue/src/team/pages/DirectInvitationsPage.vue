<script setup lang="ts">
import { displayName, displayText } from "../display-label"
import { computed, onMounted, ref } from 'vue'
import { useAuthStore } from '../auth-store'
import { decideInvitation, listInvitations, type Invitation } from '../intake-api'
import { canStartTrade } from '../access'
import { errorMessage } from '../policy-api'
import InvitationRequirements from '../InvitationRequirements.vue'

const props = defineProps<{ box: 'SENT' | 'RECEIVED' }>()
const auth = useAuthStore()
const outgoing = computed(() => props.box === 'SENT')
const title = computed(() => outgoing.value ? '보낸 초대' : '받은 직접 초대')
const rows = ref<Invitation[]>([])
const cursor = ref<string | null>(null)
const busy = ref(false)
const error = ref('')
const message = ref('')
let attempt: { signature: string; key: string } | undefined
const states: Record<string, string> = {
  PENDING: '응답 대기', ACCEPTED: '수락', DECLINED: '거절', CANCELED: '취소', EXPIRED: '기한 지남',
}
const time = (value: string) => new Date(value).toLocaleString('ko-KR', { timeZone: 'Asia/Seoul' })

async function run(work: () => Promise<void>) {
  if (busy.value) return
  busy.value = true
  error.value = message.value = ''
  try { await work() }
  catch (cause) { error.value = errorMessage(cause) }
  finally { busy.value = false }
}

function load(append = false) {
  return run(async () => {
    const page = await listInvitations(props.box, append ? cursor.value ?? undefined : undefined)
    rows.value = append ? [...rows.value, ...page.items] : page.items
    cursor.value = page.nextCursor
  })
}

function decide(row: Invitation, action: 'accept' | 'decline' | 'cancel') {
  return run(async () => {
    const signature = JSON.stringify([action, row.invitationId, row.snapshotHash])
    if (attempt?.signature !== signature) attempt = { signature, key: crypto.randomUUID() }
    const updated = await decideInvitation(row, action, attempt.key)
    rows.value = rows.value.map(item => item.invitationId === updated.invitationId ? updated : item)
    attempt = undefined
    message.value = updated.workspaceId ? '초대를 수락했어요. 계약을 협의할 수 있어요.' : '초대 상태를 기록했어요.'
  })
}
onMounted(() => load())
</script>

<template>
  <header class="page-head">
    <div>
      <h1>{{ displayText(title) }}</h1>
      <p v-if="!outgoing && auth.member" class="muted">나를 직접 초대할 때 쓰는 아이디 <strong>{{ auth.member.loginId }}</strong></p>
    </div>
    <div class="actions">
      <RouterLink v-if="outgoing" :to="{ name: 'intake' }" class="text-link">의뢰 작성</RouterLink>
      <button type="button" :disabled="busy" @click="load()">새로고침</button>
    </div>
  </header>
  <p v-if="error" class="error" role="alert">{{ error }}</p>
  <p v-if="message" class="message" role="status">{{ message }}</p>
  <p v-if="!busy && !error && !rows.length" class="panel empty">표시할 초대가 없어요.</p>
  <article v-for="row in rows" :key="row.invitationId" class="panel fields">
    <h2>{{ displayText(row.draftSnapshot.title) }}</h2>
    <p>{{ states[row.status] ?? row.status }} / 응답 기한 {{ time(row.expiresAt) }} (한국 시간)</p>
    <p v-if="!outgoing">{{ row.senderSide === 'DEVELOPER' ? '개발자' : '의뢰인' }} · {{ displayName(row.senderNickname ?? '#' + row.senderId) }}</p>
    <p>{{ row.entryMode === 'REGISTER_EXISTING' ? '기존 계약 등록' : '새 계약 협의' }}</p>
    <template v-if="(outgoing || row.status === 'ACCEPTED') && row.draftSnapshot.items">
      <p class="preserve">{{ row.draftSnapshot.brief }}</p>
      <InvitationRequirements :items="row.draftSnapshot.items" />
    </template>
    <p v-else class="muted">초대 수락 후 의뢰 내용 공개</p>
    <div class="actions">
      <RouterLink v-if="row.workspaceId" :to="{ name: 'initial-contract', params: { id: row.invitationId }, query: { workspace: row.workspaceId } }" class="text-link">계약 협의 열기</RouterLink>
      <template v-else-if="row.status === 'PENDING' && row.basisCurrent">
        <button v-if="outgoing" type="button" :disabled="busy" @click="decide(row, 'cancel')">초대 취소</button>
        <template v-else>
          <button class="primary" type="button" :disabled="busy || !canStartTrade(auth.member)" @click="decide(row, 'accept')">초대 수락하고 계약 협의 시작</button>
          <button type="button" :disabled="busy" @click="decide(row, 'decline')">초대 거절</button>
        </template>
      </template>
    </div>
  </article>
  <button v-if="cursor" type="button" :disabled="busy" @click="load(true)">초대 더 보기</button>
</template>

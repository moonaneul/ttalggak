<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { errorMessage, projectHistory, shareProjectProgress, type HistoryEvent } from './policy-api'
import { historyRecordLink } from './dashboard-links'

const props = defineProps<{ workspace: string; initiallyExpanded?: boolean; progressRevision?: string }>()
const expanded = ref(!!props.initiallyExpanded)
const items = ref<HistoryEvent[]>([])
const cursor = ref<string | null>(null)
const loading = ref(false)
const error = ref('')
const note = ref('')
const saving = ref(false)
const shareError = ref('')
let attempt: { revision: string; note: string; key: string } | undefined
const entries = computed(() => items.value.map(item => ({ item, link: historyRecordLink(props.workspace, item) })))
const clock = new Intl.DateTimeFormat('ko-KR', {
  timeZone: 'Asia/Seoul', dateStyle: 'medium', timeStyle: 'short',
})
const labels: Record<string, string> = {
  PROGRESS_SHARED: '개발 진행 상황 공유',
  WORKSPACE_OPENED: '계약 협의 시작', NEGOTIATION_CLOSED: '계약 협의 종료',
  CONTRACT_PROPOSED: '계약안 제출', CONTRACT_REJECTED: '계약안 거절',
  CONTRACT_WITHDRAWN: '계약안 철회', CONTRACT_STALE: '계약안 효력 종료',
  CONTRACT_CONFIRMED: '최초 계약 확정', REQUEST_CREATED: '업무 요청 등록',
  CHANGE_PROPOSED: '변경안 제출', CHANGE_REJECTED: '변경안 거절',
  CHANGE_WITHDRAWN: '변경안 철회', CHANGE_STALE: '변경안 효력 종료',
  CHANGE_CONFIRMED: '변경 계약 확정', DELIVERED: '납품본 제출', REDELIVERED: '수정본 재납품',
  ACCESS_CONFIRMED: '납품 자료 열람 확인', INSPECTION_STARTED: '검수 시작',
  HELP_REQUESTED: '검수 도움 요청', HELP_ANSWERED: '검수 도움 답변',
  CORRECTION_REQUESTED: '검수 후 수정 요청', INSPECTION_ACCEPTED: '검수 승인',
  SETTLEMENT_STARTED: '정산 시작', PAYMENT_RECORDED: '지급 내역 등록',
  PAYMENT_CORRECTED: '지급 내역 정정', RECEIPT_CONFIRMED: '수령 확인',
  RECEIPT_DISPUTED: '수령 이의 제기', SETTLEMENT_COMPLETED: '정산 완료',
  PROJECT_COMPLETED: '프로젝트 완료', PROJECT_CLOSED_EARLY: '프로젝트 조기 종료',
}

async function load(more = false) {
  if (loading.value) return
  loading.value = true
  error.value = ''
  if (!more) {
    items.value = []
    cursor.value = null
  }
  try {
    const page = await projectHistory(props.workspace, cursor.value)
    items.value.push(...page.items)
    cursor.value = page.nextCursor
  } catch (e) {
    error.value = errorMessage(e)
  } finally {
    loading.value = false
  }
}

async function share() {
  const revision = props.progressRevision
  const text = note.value.trim()
  if (!revision || !text || saving.value || loading.value) return
  if (!attempt || attempt.revision !== revision || attempt.note !== text) {
    attempt = { revision, note: text, key: crypto.randomUUID() }
  }
  saving.value = true
  shareError.value = ''
  try {
    await shareProjectProgress(props.workspace, revision, text, attempt.key)
    note.value = ''
    attempt = undefined
    await load()
  } catch (cause) {
    shareError.value = errorMessage(cause)
  } finally {
    saving.value = false
  }
}

function toggle() {
  expanded.value = !expanded.value
  if (expanded.value) load()
}
onMounted(() => {
  if (expanded.value) load()
})
</script>

<template>
  <div class="workspace-history">
    <button v-if="!initiallyExpanded" type="button" :aria-expanded="expanded" @click="toggle">
      {{ expanded ? '진행 이력 접기' : progressRevision ? '진행 상황과 이력 보기' : '진행 이력 보기' }}
    </button>
    <section v-if="expanded" aria-label="프로젝트 진행 이력" :aria-busy="loading">
      <form v-if="progressRevision" class="progress-form" @submit.prevent="share">
        <label>현재 진행 상황
          <textarea v-model="note" required maxlength="2000" rows="3" :disabled="saving" />
        </label>
        <button type="submit" class="primary" :disabled="saving || loading || !note.trim()">진행 상황 공유</button>
        <p v-if="shareError" class="error" role="alert">{{ shareError }}</p>
      </form>
      <div class="history-head">
        <small class="muted">최신순</small>
        <button type="button" :disabled="loading" @click="load()">이력 새로고침</button>
      </div>
      <ol v-if="entries.length">
        <li v-for="{ item, link } in entries" :key="item.eventId">
          <span class="badge event-state">{{ labels[item.kind] ?? '프로젝트 상태 변경' }}</span>
          <span v-if="item.sequenceNo != null" class="badge">{{ ['CONTRACT_CONFIRMED', 'CHANGE_CONFIRMED', 'PROGRESS_SHARED'].includes(item.kind) ? `계약 ${item.sequenceNo}차` : `${item.sequenceNo}차` }}</span>
          <time class="muted" :datetime="item.occurredAt">{{ clock.format(new Date(item.occurredAt)) }}</time>
          <p v-if="item.kind === 'PROGRESS_SHARED' && item.note" class="progress-note">{{ item.note }}</p>
          <RouterLink v-if="link" :to="link.to" class="button-link">{{ link.text.replace(/v(\d+)/, '$1차') }}</RouterLink>
        </li>
      </ol>
      <p v-if="loading" role="status">진행 이력을 불러오는 중…</p>
      <template v-else-if="error">
        <p class="error" role="alert">{{ error }}</p>
        <button type="button" @click="load(!!cursor)">다시 시도</button>
      </template>
      <button v-else-if="cursor" type="button" @click="load(true)">이전 이력 더 보기</button>
      <p v-else-if="!items.length" class="muted">아직 기록이 없어요.</p>
    </section>
  </div>
</template>

<style scoped>
.workspace-history { border-top: 1px solid var(--border); margin-top: 14px; padding-top: 12px; }
.progress-form { display: grid; gap: 8px; margin-top: 12px; }
.progress-form label { display: grid; gap: 5px; }
.progress-form textarea { width: 100%; font: inherit; padding: 8px; border: 1px solid var(--border); border-radius: 6px; }
.progress-form button { justify-self: start; }
.progress-note { white-space: pre-wrap; overflow-wrap: anywhere; margin: 6px 0; }
.history-head { display: flex; align-items: center; justify-content: space-between; gap: 8px; flex-wrap: wrap; margin-top: 12px; }
.history-head button { font-size: .84rem; padding: 5px 10px; }
ol { list-style: none; padding: 0 0 0 6px; }
li { position: relative; padding: 0 0 16px 16px; border-left: 2px solid var(--border); }
li:last-child { border: 0; padding-bottom: 0; }
li::before { content: ''; position: absolute; top: .45em; left: -5px; width: 8px; height: 8px; border-radius: 50%; background: var(--blue); }
.badge { margin-left: 8px; }
time { display: block; font-size: .85rem; margin-top: 3px; }
.workspace-history ol { display:grid; gap:10px; }
.workspace-history li { padding:16px; background:var(--soft); border-radius:12px; display:flex; flex-wrap:wrap; align-items:center; gap:8px 12px; border:0; }
.workspace-history li::before { display:none; }
.workspace-history li .badge { margin:0; }
.event-state { background:var(--green-soft); color:var(--green-text); }
.progress-note { flex-basis:100%; }
.workspace-history li a { margin-left:auto; }
.workspace-history ol { gap:20px; }
.workspace-history ol li { display:grid; grid-template-columns:auto auto minmax(0,1fr); gap:16px; align-items:center; padding:clamp(16px,3vw,26px); font-size:17px; line-height:1.75; }
.workspace-history li time { justify-self:end; font-size:15px; margin:0; }
.workspace-history li .progress-note { grid-column:1/-1; margin:0; font-size:16px; line-height:1.8; }
.workspace-history li a { grid-column:1/-1; margin:0; justify-self:start; }
@media(max-width:680px){.workspace-history ol li { grid-template-columns:auto 1fr; gap:10px; }.workspace-history li time { grid-column:1/-1; justify-self:start; }}
</style>

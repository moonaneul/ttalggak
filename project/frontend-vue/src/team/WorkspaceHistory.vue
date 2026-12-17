<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { errorMessage, projectHistory, type HistoryEvent } from './policy-api'
import { historyRecordLink } from './dashboard-links'

const props = defineProps<{ workspace: string; initiallyExpanded?: boolean }>()
const expanded = ref(!!props.initiallyExpanded)
const items = ref<HistoryEvent[]>([])
const cursor = ref<string | null>(null)
const loading = ref(false)
const error = ref('')
const entries = computed(() => items.value.map(item => ({ item, link: historyRecordLink(props.workspace, item) })))
const clock = new Intl.DateTimeFormat('ko-KR', {
  timeZone: 'Asia/Seoul', dateStyle: 'medium', timeStyle: 'short',
})
const labels: Record<string, string> = {
  WORKSPACE_OPENED: '계약 협의 시작', NEGOTIATION_CLOSED: '계약 협의 종료',
  CONTRACT_PROPOSED: '계약안 제출', CONTRACT_REJECTED: '계약안 거절',
  CONTRACT_WITHDRAWN: '계약안 철회', CONTRACT_STALE: '계약안 효력 종료',
  CONTRACT_CONFIRMED: '최초 계약 확정', REQUEST_CREATED: '업무 요청 등록',
  CHANGE_PROPOSED: '변경안 제출', CHANGE_REJECTED: '변경안 거절',
  CHANGE_WITHDRAWN: '변경안 철회', CHANGE_STALE: '변경안 효력 종료',
  CHANGE_CONFIRMED: '변경 계약 확정', DELIVERED: '납품본 제출', REDELIVERED: '수정본 재납품',
  ACCESS_CONFIRMED: '납품본 접근 확인', INSPECTION_STARTED: '검수 시작',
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
    <button type="button" :aria-expanded="expanded" @click="toggle">
      {{ expanded ? '진행 이력 접기' : '진행 이력 보기' }}
    </button>
    <section v-if="expanded" aria-label="프로젝트 진행 이력" :aria-busy="loading">
      <div class="history-head">
        <small class="muted">최신순 (한국 시간)</small>
        <button type="button" :disabled="loading" @click="load()">이력 새로고침</button>
      </div>
      <ol v-if="entries.length">
        <li v-for="{ item, link } in entries" :key="item.eventId">
          <strong>{{ labels[item.kind] ?? '프로젝트 상태 변경' }}</strong>
          <span v-if="item.sequenceNo != null" class="badge">{{ ['CONTRACT_CONFIRMED', 'CHANGE_CONFIRMED'].includes(item.kind) ? `v${item.sequenceNo}` : `${item.sequenceNo}차` }}</span>
          <time class="muted" :datetime="item.occurredAt">{{ clock.format(new Date(item.occurredAt)) }}</time>
          <RouterLink v-if="link" :to="link.to" class="text-link">{{ link.text }}</RouterLink>
        </li>
      </ol>
      <p v-if="loading" role="status">진행 이력을 불러오는 중…</p>
      <template v-else-if="error">
        <p class="error" role="alert">{{ error }}</p>
        <button type="button" @click="load(!!cursor)">다시 시도</button>
      </template>
      <button v-else-if="cursor" type="button" @click="load(true)">이전 이력 더 보기</button>
      <p v-else-if="!items.length" class="muted">아직 공유된 이력이 없어요.</p>
    </section>
  </div>
</template>

<style scoped>
.workspace-history { border-top: 1px solid var(--border); margin-top: 14px; padding-top: 12px; }
.history-head { display: flex; align-items: center; justify-content: space-between; gap: 8px; flex-wrap: wrap; margin-top: 12px; }
.history-head button { font-size: .84rem; padding: 5px 10px; }
ol { list-style: none; padding: 0 0 0 6px; }
li { position: relative; padding: 0 0 16px 16px; border-left: 2px solid var(--border); }
li:last-child { border: 0; padding-bottom: 0; }
li::before { content: ''; position: absolute; top: .45em; left: -5px; width: 8px; height: 8px; border-radius: 50%; background: var(--blue); }
.badge { margin-left: 8px; }
time { display: block; font-size: .85rem; margin-top: 3px; }
</style>

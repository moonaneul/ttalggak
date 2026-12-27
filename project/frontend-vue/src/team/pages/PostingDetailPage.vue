<script setup lang="ts">
import { displayText } from "../display-label"
import { onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import { ArrowLeft, ArrowRight } from 'lucide-vue-next'
import { postingDetail, postingHistory, postingState, errorMessage, type Posting } from '../policy-api'
import InvitationRequirements from '../InvitationRequirements.vue'
import RecruitmentPosting from '../RecruitmentPosting.vue'
import { answerLabels } from '../recruitment'

const route = useRoute()
const id = String(route.params.id)
const ownEntry = route.query.from === 'postings'
const row = ref<Awaited<ReturnType<typeof postingDetail>> | null>(null)
const error = ref('')
const loading = ref(true)
const changes = ref<Awaited<ReturnType<typeof postingHistory>>['items']>([])
const cursor = ref<string | null>(null)
const historyLoaded = ref(false)
const historyBusy = ref(false)
const historyError = ref('')
const formatDeadline = new Intl.DateTimeFormat('ko-KR', { dateStyle: 'medium', timeStyle: 'short' })
const labels: Record<string, string> = { ...answerLabels, KNOWN: '정해짐', UNDECIDED: '미정', EXCLUDED: '제외' }

async function load() {
  loading.value = true
  error.value = ''
  try { row.value = await postingDetail(id) }
  catch (cause) { error.value = errorMessage(cause) }
  finally { loading.value = false }
}

async function loadHistory(more = false) {
  if (historyBusy.value) return
  historyBusy.value = true
  historyError.value = ''
  try {
    const page = await postingHistory(id, more ? cursor.value ?? undefined : undefined)
    changes.value = more ? [...changes.value, ...page.items] : page.items
    cursor.value = page.nextCursor
    historyLoaded.value = true
  } catch (cause) { historyError.value = errorMessage(cause) }
  finally { historyBusy.value = false }
}

function openHistory(event: Event) {
  if ((event.currentTarget as HTMLDetailsElement).open && !historyLoaded.value) void loadHistory()
}

const budget = (row: Pick<Posting, 'budgetAmountWon'>) =>
  row.budgetAmountWon == null ? '협의' : row.budgetAmountWon.toLocaleString('ko-KR') + '원'

onMounted(load)

function deadline(row: Posting) {
  const date = new Date(row.recruitDeadline)
  return Number.isFinite(date.getTime()) ? formatDeadline.format(date) : '미정'
}
</script>

<template>
  <RouterLink :to="ownEntry ? '/postings' : '/notifications'" class="posting-return">
    <ArrowLeft :size="17" aria-hidden="true" /> {{ ownEntry ? '내 공고' : '알림' }}
  </RouterLink>
  <p v-if="loading" role="status">공고를 불러오는 중…</p>
  <div v-if="error" class="error"><p role="alert">{{ error }}</p><button type="button" @click="load">다시 불러오기</button></div>
  <template v-if="row">
    <RecruitmentPosting :posting="row" :labels="labels" :budget="budget(row)" :deadline="deadline(row)">
      <template #action>
        <RouterLink v-if="ownEntry" :to="{ name: 'posting-applicants', params: { id } }" class="button-link primary">
          지원자 확인 <ArrowRight :size="16" aria-hidden="true" />
        </RouterLink>
        <RouterLink v-else :to="{ name: 'recruitment', query: { posting: id } }" class="button-link">
          공고에서 지원 상태 확인 <ArrowRight :size="16" aria-hidden="true" />
        </RouterLink>
      </template>
    </RecruitmentPosting>
    <details v-if="ownEntry" class="panel history" @toggle="openHistory">
      <summary>공고 수정 이력</summary>
      <p v-if="historyBusy" role="status">수정 이력을 확인하는 중…</p>
      <div v-if="historyError" class="error">
        <p role="alert">{{ historyError }}</p>
        <button type="button" :disabled="historyBusy" @click="loadHistory()">다시 불러오기</button>
      </div>
      <p v-if="historyLoaded && !changes.length" class="muted">기록된 버전이 없어요.</p>
      <details v-for="revision in changes" :key="revision.postingRevisionId" class="history-version">
        <summary>{{ revision.revisionNo }}차 공고 <span v-if="revision.current" class="badge" :data-state="row.status">{{ postingState(row.status) }} · 현재</span></summary>
        <h2>{{ displayText(revision.snapshot.title) }}</h2>
        <p class="preserve">{{ revision.snapshot.brief }}</p>
        <dl class="facts">
          <div><dt>예산</dt><dd>{{ budget(revision.snapshot) }}</dd></div>
          <div><dt>희망 완료일</dt><dd>{{ revision.snapshot.desiredCompletionDate ?? '협의' }}</dd></div>
        </dl>
        <InvitationRequirements :items="revision.snapshot.items" label="이 버전의 요구사항" />
      </details>
      <button v-if="cursor" type="button" :disabled="historyBusy" @click="loadHistory(true)">이전 버전 더 보기</button>
    </details>
  </template>
</template>

<style scoped>
.posting-return { display: inline-flex; align-items: center; gap: 6px; margin-bottom: 14px; font-weight: 650; color: var(--muted); }
.history > summary, .history-version > summary { font-weight: 650; }
.history-version { margin-top: 12px; border-top: 1px solid var(--border); padding-top: 10px; }
.history-version > :not(summary) { margin-top: 10px; }
</style>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { ArrowLeft, ArrowRight } from 'lucide-vue-next'
import { useRoute } from 'vue-router'
import { useAuthStore } from '../auth-store'
import Recruitment from '../Recruitment.vue'
import { postingDetail, postingHistory, postingState, errorMessage, type Posting } from '../policy-api'
import InvitationRequirements from '../InvitationRequirements.vue'
import RecruitmentPosting from '../RecruitmentPosting.vue'
import { allPages, answerLabels, type Listing } from '../recruitment'

const route = useRoute()
const auth = useAuthStore()
const id = String(route.params.id)
const valid = /^[1-9][0-9]{0,18}$/.test(id)
// Personal links retain their return destination. Public links and login
// returns share the same recruitment detail, including the owner's controls.
const browse = computed(() => auth.member?.accountType !== 'USER' ||
  typeof route.query.from !== 'string' || !['postings', 'applications', 'requests', 'notifications'].includes(route.query.from))
const sources = {
  postings: ['/postings', '내 공고'], recruitment: ['/recruitment', '공고 탐색'],
  applications: ['/applications', '내 지원'], requests: ['/requests', '받은 지원 요청'],
} as const
const origin = typeof route.query.from === 'string' && Object.hasOwn(sources, route.query.from)
  ? sources[route.query.from as keyof typeof sources] : ['/notifications', '알림']
const ownEntry = ref(false)
const row = ref<Awaited<ReturnType<typeof postingDetail>> | null>(null)
const error = ref('')
const loading = ref(true)
const changes = ref<Awaited<ReturnType<typeof postingHistory>>['items']>([])
const cursor = ref<string | null>(null)
const historyLoaded = ref(false)
const historyBusy = ref(false)
const historyError = ref('')
const formatDeadline = new Intl.DateTimeFormat('ko-KR', { dateStyle: 'medium', timeStyle: 'short', timeZone: 'Asia/Seoul' })
const labels: Record<string, string> = { ...answerLabels, KNOWN: '정해짐', UNDECIDED: '미정', EXCLUDED: '제외' }

async function load() {
  loading.value = true
  error.value = ''
  try {
    // A return link is not evidence of ownership. Only show history controls
    // when this posting belongs to the signed-in member.
    const [detail, mine] = await Promise.all([
      postingDetail(id),
      route.query.from === 'postings' ? allPages<Listing>('/members/me/postings') : [],
    ])
    ownEntry.value = mine.some(posting => posting.postingId === id)
    row.value = detail
  }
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

onMounted(() => { if (valid && !browse.value) void load() })

function deadline(row: Posting) {
  const date = new Date(row.recruitDeadline)
  return Number.isFinite(date.getTime()) ? formatDeadline.format(date) : '미정'
}
</script>

<template>
  <template v-if="!valid">
    <RouterLink to="/recruitment" class="context-return"><ArrowLeft :size="16" aria-hidden="true"/>공고 탐색으로 돌아가기</RouterLink>
    <h1>공고 상세</h1>
    <p role="alert" class="error">공고 번호를 확인해 주세요.</p>
  </template>
  <Recruitment v-else-if="browse" mode="browse" :detail-id="id" />
  <template v-else>
    <RouterLink :to="origin[0]" class="context-return"><ArrowLeft :size="16" aria-hidden="true"/>{{ origin[1] }}{{ origin[1] === '내 공고' ? '로' : '으로' }} 돌아가기</RouterLink>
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
      <p v-if="row.status === 'CANCELED'" class="message">모집이 취소된 공고예요. 새로운 지원은 받지 않으며 기존 지원 이력은 보존됩니다.</p>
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
          <h2>{{ revision.snapshot.title }}</h2>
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
</template>

<style scoped>
.history > summary, .history-version > summary { font-weight: 650; }
.history-version { margin-top: 12px; border-top: 1px solid var(--border); padding-top: 10px; }
.history-version > :not(summary) { margin-top: 10px; }
</style>

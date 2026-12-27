<script setup lang="ts">
import { scopeOnly } from "../application-review"
import { computed, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import { useAuthStore } from '../auth-store'
import { errorMessage } from '../policy-api'
import { answerLabels, getApplication, getApplicationHistory, type Application, type ApplicationRevision } from '../recruitment'

const props = defineProps<{ applicationId: string }>()
const auth = useAuthStore()
const requested = useRoute().query.revision
const revisionId = typeof requested === 'string' && /^[1-9][0-9]{0,18}$/.test(requested) ? requested : undefined
const application = ref<Application>()
const rows = ref<ApplicationRevision[]>([])
const cursor = ref<string | null>(null)
const loading = ref(false)
const error = ref('')
const currentLink = computed(() => {
  const current = application.value
  if (!current) return
  const query = { application: current.applicationId }
  return current.applicantId === auth.member?.memberId
    ? { name: 'applications', query }
    : { name: 'posting-applicants', params: { id: current.postingId }, query }
})
const date = new Intl.DateTimeFormat('ko-KR', { timeZone: 'Asia/Seoul', dateStyle: 'medium', timeStyle: 'short' })

async function load(more = false) {
  if (loading.value) return
  loading.value = true
  error.value = ''
  try {
    const [current, history] = await Promise.all([
      application.value ?? getApplication(props.applicationId),
      getApplicationHistory(props.applicationId, revisionId, more ? cursor.value ?? undefined : undefined),
    ])
    application.value = current
    rows.value = more ? [...rows.value, ...history.items] : history.items
    cursor.value = history.nextCursor
  } catch (cause) {
    error.value = errorMessage(cause)
  } finally {
    loading.value = false
  }
}

onMounted(() => load())
</script>

<template>
  <header class="page-head">
    <h1>지원서 제출 이력</h1>
    <div class="actions">
      <RouterLink v-if="revisionId && application" class="text-link"
        :to="{ name: 'application-history', params: { applicationId } }">전체 제출 이력</RouterLink>
      <RouterLink v-if="currentLink" class="text-link" :to="currentLink">현재 지원서 보기</RouterLink>
    </div>
  </header>
  <p v-if="loading" role="status">제출 이력을 불러오는 중…</p>
  <p v-if="error" class="error" role="alert">{{ error }}</p>
  <div class="versions">
    <article v-for="row in rows" :key="row.applicationRevisionId" class="panel">
      <header class="workflow-bar"><h2>{{ row.revisionNo }}차 지원서</h2>
        <span class="badge" :data-state="row.current ? 'COMPLETE' : ''">{{ row.current ? '최신 제출' : '이전 제출' }}</span>
        <time class="muted" :datetime="row.submittedAt">{{ date.format(new Date(row.submittedAt)) }}</time>
      </header>
      <dl class="facts">
        <div><dt>견적</dt><dd>{{ row.quoteAmountWon.toLocaleString('ko-KR') }}원</dd></div>
        <div><dt>예상 기간</dt><dd>{{ row.durationDays }}일</dd></div>
        <div><dt>착수 가능일</dt><dd>{{ row.availableStartDate ?? '협의' }}</dd></div>
      </dl>
      <dl class="term-list"><div><dt>작업 계획</dt><dd>{{ row.workPlan }}</dd></div>
        <div><dt>추가 비용</dt><dd>{{ row.additionalCosts || '없음' }}</dd></div></dl>
      <h3>항목별 답변</h3>
      <ul>
        <li v-for="answer in row.answers" :key="answer.itemId">
          <strong>{{ row.itemTitles?.[answer.itemId] ?? '항목 #' + answer.itemId }}</strong>
          <span class="badge"> {{ answerLabels[answer.state] }}</span>
          <p v-if="answer.text && !scopeOnly(answer)" class="answer">{{ answer.text }}</p>
        </li>
      </ul>
    </article>
  </div>
  <button v-if="cursor" type="button" :disabled="loading" @click="load(true)">이전 제출 더 보기</button>
  <button v-else-if="error" type="button" :disabled="loading" @click="load()">다시 시도</button>
</template>

<style scoped>
.answer { white-space: pre-wrap; overflow-wrap: anywhere; }
.versions { max-width:860px; display:grid; gap:18px; }
.versions article { display:grid; gap:14px; min-width:0; }
.versions :is(p,h2,h3,ul) { margin:0; }
.versions ul { padding:0; list-style:none; }
.versions li { padding:12px; background:var(--soft); border-radius:10px; margin-bottom:8px; }
.versions li .badge { margin-left:10px; }
.versions li p { margin-top:8px; }
.team-app .versions { display:grid; gap:26px; }
.team-app .versions article.panel { margin:0; line-height:1.65; }
.versions .workflow-bar h2 { font-size:22px; margin:0; }
.versions time { display:block; margin-left:auto; font-size:14px; }
.versions .facts { margin:20px 0; padding:18px; background:var(--soft); border-radius:10px; }
.versions .term-list { display:grid; gap:16px; margin:22px 0; }
.versions article h3 { margin:26px 0 16px; padding-top:22px; border-top:1px solid var(--border); font-size:18px; }
.versions .answer { margin-top:8px; }
.versions .workflow-bar { justify-content:flex-start; flex-wrap:wrap; gap:8px 14px; }
</style>

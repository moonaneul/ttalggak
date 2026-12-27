<script setup lang="ts">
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
  <div class="card-grid">
    <article v-for="row in rows" :key="row.applicationRevisionId" class="panel">
      <h2>{{ row.revisionNo }}차 지원서</h2>
      <span class="badge">{{ row.current ? '최신 제출' : '이전 제출' }}</span>
      <p class="muted"><time :datetime="row.submittedAt">{{ date.format(new Date(row.submittedAt)) }}</time></p>
      <p>견적 {{ row.quoteAmountWon.toLocaleString('ko-KR') }}원 / 기간 {{ row.durationDays }}일</p>
      <p>착수 가능일 {{ row.availableStartDate ?? '협의' }}</p>
      <h3>작업 계획</h3>
      <p class="answer">{{ row.workPlan }}</p>
      <h3>추가 비용</h3>
      <p class="answer">{{ row.additionalCosts }}</p>
      <h3>항목별 답변</h3>
      <ul>
        <li v-for="(answer, index) in row.answers" :key="answer.itemId">
          <strong>{{ row.itemTitles?.[answer.itemId] ?? '요구사항 ' + (index + 1) }}</strong>
          <span> {{ answerLabels[answer.state] }}</span>
          <p v-if="answer.text" class="answer">{{ answer.text }}</p>
        </li>
      </ul>
    </article>
  </div>
  <button v-if="cursor" type="button" :disabled="loading" @click="load(true)">이전 제출 더 보기</button>
  <button v-else-if="error" type="button" :disabled="loading" @click="load()">다시 시도</button>
</template>

<style scoped>
.answer { white-space: pre-wrap; overflow-wrap: anywhere; }
</style>

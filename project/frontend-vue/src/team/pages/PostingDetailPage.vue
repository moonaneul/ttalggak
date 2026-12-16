<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { ArrowLeft } from 'lucide-vue-next'
import { useRoute } from 'vue-router'
import { useAuthStore } from '../auth-store'
import Recruitment from '../Recruitment.vue'
import { postingDetail, postingState, errorMessage, type Posting } from '../policy-api'
const route = useRoute(), row = ref<Posting | null>(null), error = ref('')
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
onMounted(async () => {
  if (!valid || browse.value) return
  try { row.value = await postingDetail(id) } catch (e) { error.value = errorMessage(e) }
})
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
  <div class="page-head"><div><p class="eyebrow">모집 공고</p><h1>{{ row?.title ?? '공고 확인' }}</h1></div></div>
  <p v-if="error" role="alert" class="error">{{ error }}</p>
  <p v-else-if="!row" role="status">공고를 확인하고 있어요.</p>
  <article v-if="row" class="panel fields posting-facts"><span class="badge">{{ postingState(row.status) }}</span><p class="preserve">{{ row.brief }}</p><dl class="facts"><div><dt>예상 예산</dt><dd>{{ row.budgetMode === 'AMOUNT' ? row.budgetAmountWon?.toLocaleString('ko-KR') + '원' : '협의' }}</dd></div><div><dt>희망 완료일</dt><dd>{{ row.desiredCompletionDate ?? '협의' }}</dd></div></dl><h2>요청한 기능과 조건</h2><ul><li v-for="item in row.items" :key="item.itemId"><strong>{{ item.title }}</strong> <span v-if="item.state === 'EXCLUDED'" class="badge">범위에서 제외</span><p>{{ item.text || '협의가 필요해요.' }}</p></li></ul><p v-if="row.status === 'CANCELED'" class="message">모집이 취소된 공고예요. 새로운 지원은 받지 않으며 기존 지원 이력은 보존됩니다.</p></article>
  </template>
</template>

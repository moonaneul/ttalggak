<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import { postingDetail, postingState, errorMessage, type Posting } from '../policy-api'
const route = useRoute(), row = ref<Posting | null>(null), error = ref('')
onMounted(async () => { try { row.value = await postingDetail(String(route.params.id)) } catch (e) { error.value = errorMessage(e) } })
</script>
<template>
  <div class="page-head"><div><p class="eyebrow">모집 공고</p><h1>{{ row?.title ?? '공고 확인' }}</h1></div><RouterLink to="/notifications" class="text-link">알림으로 돌아가기</RouterLink></div>
  <p v-if="error" role="alert" class="error">{{ error }}</p>
  <article v-if="row" class="panel fields"><span class="badge">{{ postingState(row.status) }}</span><p class="preserve">{{ row.brief }}</p><dl class="facts"><div><dt>예상 예산</dt><dd>{{ row.budgetMode === 'AMOUNT' ? row.budgetAmountWon?.toLocaleString('ko-KR') + '원' : '협의' }}</dd></div><div><dt>희망 완료일</dt><dd>{{ row.desiredCompletionDate ?? '협의' }}</dd></div></dl><h2>요청한 기능과 조건</h2><ul><li v-for="item in row.items" :key="item.itemId"><strong>{{ item.title }}</strong><p>{{ item.text || '협의가 필요해요.' }}</p></li></ul><p v-if="row.status === 'CANCELED'" class="message">모집이 취소된 공고예요. 새로운 지원은 받지 않으며 기존 지원 이력은 보존됩니다.</p></article>
</template>

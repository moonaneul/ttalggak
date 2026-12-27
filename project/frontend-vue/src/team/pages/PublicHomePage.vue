<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { ArrowRight, Plus } from 'lucide-vue-next'
import { useAuthStore } from '../auth-store'
import { canStartTrade } from '../access'
import PostingCard from '../PostingCard.vue'
import HelpTip from '../HelpTip.vue'
import { publicGet } from '../session-api-client'
import type { Summary } from '../policy-api'

const auth = useAuthStore()
const recent = ref<Summary[]>([])
const latest = computed(() => recent.value.slice(0, 3))
const higherBudget = computed(() => recent.value.slice(3)
  .filter(posting => posting.budgetAmountWon != null)
  .sort((a, b) => Number(b.budgetAmountWon) - Number(a.budgetAmountWon))
  .slice(0, 3))
const recentError = ref(false)
const recentLoading = ref(false)

async function loadRecent() {
  recentLoading.value = true
  recentError.value = false
  try { recent.value = (await publicGet<{ items: typeof recent.value }>('/postings?status=OPEN&limit=20')).items }
  catch { recentError.value = true }
  finally { recentLoading.value = false }
}

onMounted(loadRecent)
</script>

<template>
  <div class="public-home">
    <section class="landing-hero">
      <h1>개발 외주의 시작, <em>딸깍</em></h1>
      <div class="landing-actions">
        <RouterLink v-if="!auth.member || canStartTrade(auth.member)" :to="{ name: 'intake', query: { draft: 'new' } }" class="button-link primary">
          <Plus :size="17" aria-hidden="true" /> 개발 의뢰하기
        </RouterLink>
        <RouterLink :to="{ name: 'recruitment' }" class="button-link">공고 탐색</RouterLink>
      </div>
    </section>
    <section class="landing-projects" aria-labelledby="landing-projects-title">
      <header class="section-heading"><h2 id="landing-projects-title">새로 올라온 공고</h2><RouterLink to="/recruitment" class="text-link">전체 공고 보기 <ArrowRight :size="15" aria-hidden="true" /></RouterLink></header>
      <p v-if="recentLoading" role="status" class="muted">공고를 불러오는 중…</p>
      <div v-else-if="recentError" class="panel fields"><p role="alert">공고를 불러오지 못했어요.</p><button type="button" @click="loadRecent">다시 불러오기</button></div>
      <p v-else-if="!recent.length" class="panel muted">현재 모집 중인 공고가 없어요.</p>
      <div v-else class="posting-grid">
        <PostingCard v-for="row in latest" :key="row.postingId" heading="h3" :posting="row"
          :to="{ name:'recruitment', query: { posting:row.postingId } }" />
      </div>
    </section>
    <section v-if="higherBudget.length && !recentLoading && !recentError" class="landing-projects budget-picks" aria-labelledby="budget-title">
      <h2 id="budget-title"><HelpTip label="공고 선정 기준"><template #anchor>예산이 높은 공고</template>최근 공고 20건 중 위에 나온 공고와 예산 협의 건을 빼고, 예산이 큰 순서로 보여요.</HelpTip>
      </h2>
      <div class="posting-grid">
        <PostingCard v-for="row in higherBudget" :key="row.postingId" heading="h3" :posting="row"
          :to="{ name:'recruitment', query: { posting:row.postingId } }" />
      </div>
    </section>
  </div>
</template>

<style scoped>
.public-home { max-width: 1180px; margin: 0 auto; display: grid; gap: clamp(28px, 3.5vw, 44px); }
.landing-hero { display:flex; align-items:center; justify-content:space-between; flex-wrap:wrap; gap:20px; padding-block:clamp(12px,3vw,32px); }
.landing-hero h1 { font-size:clamp(26px,3.2vw,42px); letter-spacing:-.055em; word-break:keep-all; line-height:1.3; }
.landing-hero em { color:#b94a0f; font-style:normal; }
.landing-actions { display:flex; flex-wrap:wrap; gap:10px; }
.landing-projects { display:grid; gap:16px; min-width:0; }
.landing-projects .section-heading { margin:0; }
.landing-projects h2 { font-size:clamp(20px,2vw,24px); }
.landing-projects .text-link { display:inline-flex; align-items:center; gap:5px; }
.budget-picks { border-top:1px solid var(--border); padding-top:clamp(24px,3vw,36px); }
@media (max-width:560px) {
  .landing-actions { width:100%; }
  .landing-actions > a { flex:1; }
  .landing-projects .text-link { font-size:13px; }
}
</style>

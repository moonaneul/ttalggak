<script setup lang="ts">
import { computed, ref } from 'vue'
import { ArrowRight, ChevronRight, FileText, Search } from 'lucide-vue-next'
import WorkflowHeading from './WorkflowHeading.vue'
import { journey } from './journey'
import restaurant from './assets/home.webp'

defineProps<{ guide?: boolean }>()
const query = ref('')
const showPost = computed(() => journey.posting && [journey.posting.title, journey.posting.shop, ...journey.posting.features].join(' ').toLocaleLowerCase().includes(query.value.trim().toLocaleLowerCase()))
const steps = [
  { title: '만들고 싶은 일을 설명합니다', description: '상담에서 원하는 기능을 말하면 수정할 수 있는 공고 초안이 만들어집니다.' },
  { title: '개발자 작업 사례와 제안을 살펴봅니다', description: '필요한 기능을 얼마나 맡길 수 있는지 확인하고, 적합한 후보에게 지원을 요청합니다.' },
  { title: '같은 계약에 동의합니다', description: '작업 범위, 일정, 금액을 맞춘 뒤 합의합니다. 개발 중 추가 요청도 같은 프로젝트에서 논의합니다.' },
  { title: '계약 기준으로 결과를 확인합니다', description: '납품 결과에 부족한 부분을 기록하고 다시 확인합니다. 검수 이후 지급과 수령 내역을 남깁니다.' },
]
</script>

<template>
  <div class="wrap route journey-page public-page">
    <template v-if="guide">
      <WorkflowHeading title="딸깍 이용 방법" summary="처음 맡기는 외주도 필요한 기능부터 차근차근 정리할 수 있어요." section="이용 안내" :actor="false" />
      <section class="panel workflow-panel"><div class="flow-body"><ol class="public-steps"><li v-for="step in steps" :key="step.title"><h2>{{ step.title }}</h2><p>{{ step.description }}</p></li></ol></div><footer class="flow-actions"><RouterLink class="button primary" to="/consult">AI 상담 시작 <ArrowRight :size="18" /></RouterLink></footer></section>
    </template>
    <template v-else>
      <WorkflowHeading title="공고 탐색" summary="게시된 시연 공고를 살펴보거나 레스토랑 외주 사례에서 시작해 보세요." section="공고 탐색" :actor="false" />
      <div class="flow-split">
        <section class="panel workflow-panel">
          <header class="panel-heading"><span class="soft-icon"><FileText :size="20" /></span><h2>모집 공고</h2></header>
          <div class="flow-body">
            <label class="developer-search"><Search :size="18" /><input v-model="query" type="search" aria-label="공고 검색" placeholder="제목이나 기능 검색"></label>
            <article v-if="showPost && journey.posting" class="listed-post">
              <img :src="restaurant" alt="레스토랑 외주 상황을 보여 주는 시연 이미지" width="150" height="100">
              <div><span class="tone" :data-tone="journey.revisions.length ? 'unknown' : 'included'">{{ journey.revisions.length ? '모집 완료' : '모집 중' }}</span><h3>{{ journey.posting.title }}</h3><p>{{ journey.posting.budget }} · {{ journey.posting.features.join(' · ') }}</p></div>
              <RouterLink class="button outline" to="/browse/posting">공고 상세 <ChevronRight :size="17" /></RouterLink>
            </article>
            <p v-else>{{ journey.posting ? '검색과 일치하는 공고가 없어요.' : '이 시연에서 아직 게시한 공고가 없어요.' }}</p>
          </div>
        </section>
        <aside class="panel workflow-panel"><header class="panel-heading"><span class="soft-icon neutral"><FileText :size="20" /></span><h2>레스토랑 외주 예시</h2></header><div class="flow-body"><p>전화로 받던 예약을 온라인으로 바꾸고 싶은 사장님의 의뢰부터 시작할 수 있어요.</p><RouterLink v-if="journey.role === 'owner'" class="button primary" to="/consult">의뢰 상담 시작 <ArrowRight :size="18" /></RouterLink></div></aside>
      </div>
    </template>
  </div>
</template>

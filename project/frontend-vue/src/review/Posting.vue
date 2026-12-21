<script setup lang="ts">
import { reactive, ref } from 'vue'
import { ArrowRight, ClipboardList, ListChecks } from 'lucide-vue-next'
import { availableFeatures, review } from './model'
import { budgetOptions, unlockStage, journey, publish } from './journey'
import { canCompareOffers, isPostingOwner } from './access'
import WorkflowHeading from './WorkflowHeading.vue'

defineProps<{ publicDetail?: boolean }>()

const form = reactive({
  title: review.brief.title, shop: '작은 이탈리안 레스토랑', reason: review.brief.reason,
  features: [...review.brief.features], budget: budgetOptions[2], requestedDate: '', cancellation: review.cancelPolicy,
})
const preview = ref(false)
function submit() {
  if (!preview.value) { preview.value = true; return }
  if (publish(form, review.brief.reason)) unlockStage('/developers')
}
</script>

<template>
  <div class="wrap route journey-page">
    <WorkflowHeading :title="journey.posting || preview ? '외주 공고 확인' : '외주 공고 작성'" summary="상담에서 정리한 내용을 확인하고 개발자에게 공개합니다." section="외주 의뢰" :actor="!publicDetail" />
    <div class="flow-split">
      <section v-if="journey.posting || preview" class="panel workflow-panel">
        <header class="panel-heading"><span class="soft-icon"><ClipboardList :size="21" /></span><h2>{{ (journey.posting ?? form).title }}</h2><span class="status panel-status">{{ journey.posting ? '모집 중' : '게시 전' }}</span></header>
        <div class="flow-body">
          <dl class="facts-grid"><div><dt>의뢰인</dt><dd>{{ (journey.posting ?? form).shop }}</dd></div><div><dt>희망 예산</dt><dd>{{ (journey.posting ?? form).budget }}</dd></div><div><dt>희망 완료일</dt><dd>{{ (journey.posting ?? form).requestedDate || '개발자와 협의' }}</dd></div></dl>
          <h3>의뢰 내용</h3><p class="body-copy">{{ (journey.posting ?? form).reason }}</p>
          <h3>공고에 포함할 기능</h3><ul class="bullet-list"><li v-for="feature in (journey.posting ?? form).features" :key="feature">{{ feature }}</li></ul>
          <div v-if="(journey.posting ?? form).features.includes('온라인 예약')" class="info-line"><ListChecks :size="19" /><span>예약 취소 조건 · {{ (journey.posting ?? form).cancellation || '계약 전에 협의' }}</span></div>
        </div>
        <footer class="flow-actions">
          <template v-if="!journey.posting"><button class="button outline" type="button" @click="preview = false">내용 수정</button><button class="button primary" type="button" @click="submit">공고 게시 <ArrowRight :size="18" /></button></template>
          <template v-else-if="!publicDetail && isPostingOwner()">
            <RouterLink v-if="canCompareOffers()" class="button outline" to="/compare">받은 제안 보기</RouterLink>
            <RouterLink class="button primary" to="/developers">이 공고의 개발자 추천 <ArrowRight :size="18" /></RouterLink>
          </template>
          <RouterLink v-else class="button outline" to="/browse">공고 목록</RouterLink>
        </footer>
      </section>
      <form v-else class="panel workflow-panel" @submit.prevent="submit">
        <header class="panel-heading"><span class="soft-icon"><ClipboardList :size="21" /></span><h2>공고 정보</h2></header>
        <div class="flow-body flow-fields">
          <div class="field-pair"><label class="field-label">공고 제목<input v-model="form.title" required maxlength="100"></label><label class="field-label">매장 이름<input v-model="form.shop" required></label></div>
          <label class="field-label">의뢰 내용<textarea v-model="form.reason" rows="4" required></textarea></label>
          <div class="field-pair"><label class="field-label">희망 예산<select v-model="form.budget"><option v-for="budget in budgetOptions" :key="budget">{{ budget }}</option></select></label><label class="field-label">희망 완료일<input v-model="form.requestedDate" type="date"></label></div>
          <fieldset class="feature-fields"><legend>필요한 기능</legend><label v-for="feature in availableFeatures" :key="feature" class="feature-toggle"><input v-model="form.features" type="checkbox" :value="feature"> {{ feature }}</label></fieldset>
          <label v-if="form.features.includes('온라인 예약')" class="field-label">예약 취소 조건<input v-model="form.cancellation" placeholder="계약 전에 협의"></label>
        </div>
        <footer class="flow-actions"><RouterLink class="button outline" to="/consult">상담으로 돌아가기</RouterLink><button class="button primary" :disabled="!form.features.length">공고 미리보기 <ArrowRight :size="18" /></button></footer>
      </form>
      <aside class="panel workflow-panel">
        <header class="panel-heading"><span class="soft-icon neutral"><ListChecks :size="20" /></span><h2>게시 전에 확인하세요</h2></header>
        <div class="flow-body"><p>개발자가 무엇을 만들어야 할지 알 수 있도록 필요한 기능을 적어 주세요.</p><p>예산과 희망 날짜를 먼저 공유하고, 실제 견적과 취소 조건은 계약 전에 양쪽이 확인합니다.</p></div>
      </aside>
    </div>
    <p v-if="journey.error" class="error flow-error" role="alert">{{ journey.error }}</p>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, onUnmounted, reactive, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { ArrowRight, FileText, Sparkles } from 'lucide-vue-next'
import { formatMoney, people, type PersonId } from '../studio-content'
import { checkResultNames, chooseOffer, goTo, inviteStatus, journey, submitOffer, unlockStage, type Checks } from './journey'
import RolePicker from './RolePicker.vue'
import WorkflowHeading from './WorkflowHeading.vue'

defineProps<{ compare: boolean }>()
const router = useRouter()
const invited = computed(() => Object.keys(journey.invites) as PersonId[])
const offers = computed(() => (Object.keys(people) as PersonId[]).flatMap(id => {
  const offer = journey.offers[id]
  return offer ? [{ id, name: people[id].name, ...offer }] : []
}))
const features = computed(() => journey.posting?.features ?? [])
const summary = computed(() => offers.value.map(offer => ({
  id: offer.id, name: offer.name,
  included: features.value.filter(feature => offer.features[feature] === 'included').length,
  excluded: features.value.filter(feature => offer.features[feature] === 'excluded'),
  unanswered: features.value.filter(feature => (offer.features[feature] ?? 'unknown') === 'unknown'),
})))
const draft = reactive({ amount: 0, days: 0, remarks: '', checks: {} as Checks })
const now = ref(Date.now())
let clock: number | undefined
onMounted(() => { clock = window.setInterval(() => { now.value = Date.now() }, 1000) })
onUnmounted(() => window.clearInterval(clock))
watch(() => journey.account, id => {
  const person = people[id]
  const offer = journey.offers[id]
  draft.amount = offer?.amount ?? person.price
  draft.days = offer?.days ?? person.days
  draft.remarks = offer?.remarks ?? person.evidence
  draft.checks = offer?.features ? { ...offer.features } : Object.fromEntries(features.value.map(feature => [feature, id === 'booking' || feature === '점주용 관리' ? 'included' : feature === '메뉴 소개' ? 'excluded' : 'unknown']))
}, { immediate: true })
function submit() {
  if (!submitOffer(draft.amount, draft.days, draft.remarks, draft.checks)) return
  unlockStage('/compare')
}
function select(id: PersonId) {
  if (chooseOffer(id)) router.push(goTo('/contract'))
}
</script>

<template>
  <div class="wrap route journey-page">
    <template v-if="compare">
      <WorkflowHeading title="AI 제안 비교" summary="개발자가 제출한 견적과 작업 범위를 공고의 필수 기능과 비교해요." section="제안 관리" />
      <RolePicker :candidates="[]" />
      <section class="panel workflow-panel">
        <header class="panel-heading"><span class="soft-icon"><Sparkles :size="20" /></span><div><h2>공고와 제출 제안</h2><p>시연용 비교 · 제안에 표시된 범위를 대조한 결과</p></div><span class="status panel-status">제출 {{ offers.length }}건</span></header>
        <div class="flow-body">
          <section class="offer-summary" aria-label="AI 비교 요약">
            <h3>필수 기능을 어디까지 맡길 수 있나요?</h3>
            <div v-for="item in summary" :key="item.id"><b>{{ item.name }}</b><p>필수 {{ features.length }}개 중 {{ item.included }}개 포함<span v-if="item.excluded.length"> · 제외 {{ item.excluded.join(', ') }}</span><span v-if="item.unanswered.length"> · 확인할 항목 {{ item.unanswered.join(', ') }}</span></p></div>
            <small>시연용 요약 · 공고의 필수 기능과 제안서에 표시된 범위를 비교했어요. 설명이 없는 기능은 확인이 필요해요.</small>
          </section>
          <div class="matrix" :style="{ '--columns': String(offers.length + 1) }">
            <div class="matrix-label"><strong>공고의 필수 기능</strong><span v-for="feature in features" :key="feature">{{ feature }}</span></div>
            <div v-for="offer in offers" :key="offer.id" class="matrix-offer">
              <div class="matrix-provider"><h3>{{ offer.name }}</h3><span>{{ formatMoney(offer.amount) }} · {{ offer.days }}일</span></div>
              <div v-for="feature in features" :key="feature"><span class="matrix-mobile-label">{{ feature }}</span><span class="tone" :data-tone="offer.features[feature] ?? 'unknown'">{{ checkResultNames[offer.features[feature] ?? 'unknown'] }}</span></div>
            </div>
          </div>
          <div class="proposal-notes">
            <article v-for="offer in offers" :key="offer.id" class="note-box">
              <h3>{{ offer.name }} · 제안서에 적은 설명</h3><blockquote>{{ offer.remarks }}</blockquote>
              <p v-if="offer.features['문자 안내'] === 'unknown' && offer.remarks.includes('문자 인증')" class="comparison-question">확인할 내용 · 문자 인증 외에 예약 결과도 문자로 안내하나요?</p>
              <p v-else-if="features.some(feature => offer.features[feature] !== 'included')" class="comparison-question">확인할 내용 · 제외되거나 범위가 비어 있는 기능을 포함할 수 있나요?</p>
              <p v-else class="comparison-question">확인할 내용 · 예약 취소나 세부 운영 기준을 계약 전에 합의하세요.</p>
              <button v-if="journey.role === 'owner' && !journey.revisions.length" class="button primary" type="button" @click="select(offer.id)">{{ offer.name }}와 협의 <ArrowRight :size="17" /></button>
            </article>
          </div>
        </div>
        <footer class="flow-actions"><RouterLink class="button outline" to="/developers">다른 후보에게 지원 요청</RouterLink></footer>
      </section>
    </template>
    <template v-else>
      <WorkflowHeading title="개발자 제안 제출" summary="받은 지원 요청을 확인하고 금액, 기간, 포함 범위를 제출합니다." section="제안 관리" />
      <RolePicker :candidates="invited" />
      <div class="flow-split">
        <form v-if="journey.role === 'developer' && ['pending', 'submitted'].includes(inviteStatus(journey.account, now)) && !journey.candidate" class="panel workflow-panel" @submit.prevent="submit">
          <header class="panel-heading"><span class="soft-icon"><FileText :size="20" /></span><h2>{{ people[journey.account].name }}의 제안서</h2></header>
          <div class="flow-body flow-fields">
            <div class="field-pair"><label class="field-label">제안 금액 (만 원)<input v-model.number="draft.amount" type="number" min="1" max="10000" required></label><label class="field-label">개발 기간 (일)<input v-model.number="draft.days" type="number" min="1" max="365" required></label></div>
            <label class="field-label">작업 설명<textarea v-model="draft.remarks" rows="3" required></textarea></label>
            <fieldset class="feature-fields offer-features"><legend>기능별 포함 여부</legend>
              <label v-for="feature in features" :key="feature" class="field-label feature-answer">{{ feature }}<select v-model="draft.checks[feature]"><option v-for="(label, value) in checkResultNames" :key="value" :value="value">{{ label }}</option></select></label>
            </fieldset>
          </div>
          <footer class="flow-actions"><p v-if="journey.offers[journey.account]" role="status">제안 제출 완료</p><button class="button primary">{{ journey.offers[journey.account] ? '제안 수정' : '제안 제출' }} <ArrowRight :size="17" /></button></footer>
        </form>
        <section v-else class="panel workflow-panel"><header class="panel-heading"><span class="soft-icon"><FileText :size="20" /></span><h2>제안 작성 상태</h2></header><div class="flow-body"><p>{{ journey.role === 'owner' ? '개발자가 받은 요청을 확인하고 제안을 제출하면 비교할 수 있어요.' : '기한이 지났거나 계약 협의가 시작된 요청이에요.' }}</p><RouterLink v-if="journey.role === 'owner' && offers.length" class="button primary" to="/compare">받은 제안 보기</RouterLink><RouterLink v-else-if="journey.role === 'owner'" class="button outline" to="/developers">이 공고의 추천 후보</RouterLink><RouterLink v-else class="button outline" to="/browse">공고 탐색</RouterLink></div></section>
        <aside class="panel workflow-panel">
          <header class="panel-heading"><span class="soft-icon neutral"><FileText :size="20" /></span><h2>받은 외주 공고</h2></header>
          <div class="flow-body"><h3>{{ journey.posting?.title }}</h3><p class="body-copy">{{ journey.posting?.reason }}</p><ul class="bullet-list"><li v-for="feature in features" :key="feature">{{ feature }}</li></ul><p v-if="journey.posting?.cancellation"><b>예약 운영 조건</b> · {{ journey.posting.cancellation }}</p><div class="info-line">희망 예산 · {{ journey.posting?.budget }}</div></div>
        </aside>
      </div>
    </template>
    <p v-if="journey.error" class="error flow-error" role="alert">{{ journey.error }}</p>
  </div>
</template>

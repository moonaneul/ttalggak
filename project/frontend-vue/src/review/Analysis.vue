<script setup lang="ts">
import { computed } from 'vue'
import { useRouter } from 'vue-router'
import { ArrowLeft, ArrowRight, CalendarDays, FileText, GitCompareArrows, MessageSquare, Sparkles, Wallet } from 'lucide-vue-next'
import { analyzeChange, review } from './model'
import { formatMoney, reminderText } from '../studio-content'
import { developerName, goTo, inJourney, journey, latestContract, participant, submitRequest } from './journey'
import ProjectNav from './ProjectNav.vue'
import ProjectProgress from './ProjectProgress.vue'
import RolePicker from './RolePicker.vue'
const router = useRouter()
const sharedReview = computed(() => participant() ? journey.changeReview : null)
const baseline = computed(() => sharedReview.value?.basis ?? journey.revisions[0])
const consultation = computed(() => inJourney ? sharedReview.value?.consultation : '점주가 예약을 승인·거절하면 손님에게 결과를 문자로 알려 주세요.')
const editable = computed(() => !inJourney || (latestContract()?.version === 1 && !journey.deliveries.length && journey.role === 'owner'))
if (inJourney) {
  const desired = journey.request || reminderText
  if (review.checkedChange !== desired) review.checkedChange = ''
  review.changeText = desired
}

const requestText = computed({ get: () => editable.value ? review.changeText : participant() ? journey.request : '', set: value => { if (editable.value) review.changeText = value } })
const fresh = computed(() => inJourney ? !!sharedReview.value && journey.request === requestText.value.trim() : Boolean(review.checkedChange) && review.checkedChange === review.changeText.trim())
const kind = computed(() => inJourney ? sharedReview.value?.kind ?? '' : review.changeKind)
const verdict = computed(() => ({
  additional: '추가 작업 후보',
  covered: inJourney ? '보완 후보' : '기존 범위 후보',
  clarify: '추가 확인 필요',
  '': '분석 전',
}[kind.value]))
const headline = computed(() => ({
  additional: '기존 계약에 없는 추가 기능일 수 있어요.',
  covered: '기존 계약에서 다루는 요청일 수 있어요.',
  clarify: '조건을 더 확인해야 범위를 판단할 수 있어요.',
  '': '',
}[kind.value]))
const explanation = computed(() => ({
  additional: '상담에서 요청한 승인·거절 결과 문자와 방문 전날 자동 문자는 발송 시점이 달라요. 계약 v1의 ‘문자 안내’가 어디까지 포함하는지 확인하세요.',
  covered: '승인·거절 결과 통지는 상담에서 다룬 범위예요. 실제 미이행 여부와 v1의 세부 범위를 함께 확인하세요.',
  clarify: '공유된 계약과 공고에서 확인되는 정보만으로 범위를 판단하기 어려워요. 원하는 발송 조건을 확인하세요.',
  '': '',
}[kind.value]))
const questions = computed(() => kind.value === 'additional'
  ? ['방문 전날 몇 시에, 어떤 예약을 대상으로 발송하나요?', '취소 예약은 제외하나요? 발송 실패는 어떻게 확인하나요?']
  : ['언제, 누구에게, 어떤 메시지를 보내야 하는지 확인하세요.', '기존 기능과 달라지는 동작이 있다면 구체적으로 적어 주세요.'])
const nextAction = computed(() => kind.value === 'additional' ? '변경 협의 시작' : '확인 질문 초안 만들기')
const dayBefore = computed(() => fresh.value && !!consultation.value && kind.value === 'additional' && requestText.value.includes('전날'))
const developerCanDiscuss = computed(() => inJourney && participant() && journey.role === 'developer' && latestContract()?.version === 1 && !journey.deliveries.length && !!sharedReview.value)
function compareRequest() {
  if (!editable.value) return
  analyzeChange(review.changeText)
  if (inJourney && review.changeKind) submitRequest(review.changeText, review.changeKind)
}
function prepareNext() {
  review.discussionReady = true
  if (inJourney && kind.value === 'additional') router.push(goTo('/amend'))
}
</script>

<template>
  <div class="wrap route analysis-page">
    <nav class="crumb" aria-label="페이지 경로"><RouterLink :to="inJourney ? '/project' : '/'"><ArrowLeft :size="16" /> {{ inJourney ? '프로젝트' : '홈' }}</RouterLink><span> / </span><span>변경 요청</span></nav>
    <section class="project-band" aria-label="현재 계약 요약">
      <div><p>진행 중인 시연 프로젝트</p><h2>{{ (inJourney && journey.posting?.title) || '레스토랑 메뉴·예약 웹사이트' }}</h2></div>
      <div class="project-facts">
        <div><FileText :size="17" /><span>{{ latestContract()?.version === 2 ? '요청 당시 계약' : '현행 계약' }} <b>v1</b></span></div>
        <div><Wallet :size="17" /><span>계약금 <b>{{ formatMoney(baseline?.amount ?? 300) }}</b></span></div>
        <div><CalendarDays :size="17" /><span>개발 기간 <b>{{ baseline?.days ?? 21 }}일</b></span></div>
      </div>
    </section>
    <header class="route-heading"><div><h1>계약 변경 분석</h1><p>새로 하고 싶은 일과 계약에 포함된 일을 비교해 보세요.</p></div><div class="button-row"><span class="status"><Sparkles :size="15" /> 시연용 분석</span><span v-if="inJourney" class="status actor-label">{{ journey.role === 'developer' ? developerName() + ' · 개발자' : '레스토랑 사장님 · 의뢰인' }}</span></div></header>
    <RolePicker v-if="inJourney" />
    <ProjectProgress v-if="inJourney" />
    <ProjectNav v-if="inJourney" />
    <div v-if="!inJourney || participant()" class="analysis-grid">
      <section class="panel evidence-panel" aria-labelledby="evidence-title">
        <header class="panel-heading"><span class="soft-icon neutral"><GitCompareArrows :size="20" /></span><h2 id="evidence-title">기존 계약과 새 요청</h2></header>
        <div class="comparison-grid">
          <form class="new-request" @submit.prevent="compareRequest">
            <label for="request-text" class="comparison-label"><MessageSquare :size="17" /> 사장님의 새 요청</label>
            <textarea id="request-text" v-model="requestText" rows="4" aria-label="변경 요청 내용" :readonly="!editable"></textarea>
            <button v-if="editable" type="submit" class="button primary" :disabled="!review.changeText.trim()"><Sparkles :size="17" /> 범위 비교하기</button>
          </form>
          <section class="contract-evidence">
            <p class="comparison-label"><FileText :size="17" /> 분석 기준 계약 v1</p>
            <h3>포함 · {{ inJourney ? baseline?.features.join(' · ') : '문자 안내' }}</h3>
            <p v-if="inJourney" class="clause-meta">제외 · {{ baseline?.excluded.join(' · ') || '명시된 항목 없음' }}</p>
            <template v-if="consultation"><p class="clause-meta">{{ inJourney ? '공고에 공유된 최초 상담의 요청' : '최초 상담의 요청' }}</p><blockquote>{{ consultation }}</blockquote></template>
          </section>
        </div>
        <div v-if="dayBefore" class="timing-comparison" aria-label="발송 시점 비교">
          <div><span>새로 요청한 발송 시점</span><strong>방문 전날</strong><small>방문 일정 미리 안내</small></div>
          <div><span>상담에서 요청한 발송 시점</span><strong>{{ inJourney ? '예약 승인·거절 시' : '예약 승인·거절 직후' }}</strong><small>예약 처리 결과 안내</small></div>
        </div>
      </section>
      <aside class="panel opinion-panel" aria-labelledby="opinion-title">
        <header class="panel-heading"><span class="soft-icon"><Sparkles :size="20" /></span><h2 id="opinion-title">AI 검토 의견</h2></header>
        <div class="opinion-content" aria-live="polite">
          <template v-if="fresh">
            <div class="verdict" :class="kind"><span></span>{{ verdict }}</div>
            <h3 class="opinion-headline">{{ headline }}</h3>
            <p class="opinion-reason">{{ explanation }}</p>
            <p class="opinion-baseline">근거 · 계약 v1 기능 범위{{ consultation ? ' / 상담 요청' : '' }}</p>
            <h3>개발자에게 확인할 질문</h3>
            <ul class="questions-list"><li v-for="question in questions" :key="question">{{ question }}</li></ul>
            <p class="opinion-policy">비용·일정과 변경 여부는 의뢰인과 개발자가 협의해 확정합니다.</p>
          </template>
          <p v-else class="opinion-empty">{{ editable ? '새 요청을 적고 범위를 비교하면 판단 후보와 확인 질문이 표시됩니다.' : '의뢰인이 요청과 검토 의견을 등록하면 여기에 표시됩니다.' }}</p>
        </div>
        <footer v-if="fresh && editable" class="panel-actions">
          <button v-if="!review.discussionReady || inJourney && review.changeKind === 'additional'" class="button primary full" type="button" @click="prepareNext">{{ nextAction }} <ArrowRight :size="18" /></button>
          <p v-else class="discussion" role="status"><b>{{ review.changeKind === 'additional' ? '협의 초안을 준비했어요.' : '확인 질문 초안을 준비했어요.' }}</b> 현재 계약은 v1입니다.</p>
        </footer>
        <footer v-else-if="developerCanDiscuss" class="panel-actions"><button class="button primary full" type="button" @click="router.push(goTo('/amend'))">비용·일정 협의 열기 <ArrowRight :size="17" /></button></footer>
      </aside>
    </div>
    <p v-if="inJourney && journey.error" class="error flow-error" role="alert">{{ journey.error }}</p>
  </div>
</template>

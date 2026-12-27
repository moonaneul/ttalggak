<script setup lang="ts">
import { computed, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ArrowRight, FileCheck2, FileText, Handshake, MessageSquare } from 'lucide-vue-next'
import { formatMoney } from '../studio-content'
import { agreeAmendment, agreeContract, answerQuestion, askQuestion, currentOffer, defaultAmendment, defaultTerms, developerName, goTo, journey, latestContract, saveTerms, submitAmendment } from './journey'
import { demoDate } from './timeline'
import RolePicker from './RolePicker.vue'
import WorkflowHeading from './WorkflowHeading.vue'
import ProjectNav from './ProjectNav.vue'

const props = defineProps<{ change: boolean }>()
const router = useRouter()
const question = ref(journey.question || '손님이 방문 몇 시간 전까지 직접 취소할 수 있나요?')
const answer = ref(journey.answer || defaultTerms)
const terms = ref(journey.terms || '세부 운영 조건은 양측이 합의한 내용을 따릅니다.')
const amendment = reactive({ ...(journey.amendment ?? defaultAmendment) })
const offered = computed(() => currentOffer())
const locked = computed(() => props.change ? latestContract()?.version === 2 : journey.revisions.length > 0)
const agreement = computed(() => props.change ? journey.amendmentAgreement : journey.agreement)
const required = computed(() => {
  if (locked.value || agreement.value[journey.role]) return false
  return props.change ? Boolean(journey.amendment) : Boolean(offered.value && journey.terms && terms.value.trim() === journey.terms)
})
const original = computed(() => journey.revisions[0])
const scope = computed(() => Object.entries(offered.value?.features ?? {}))
const proposed = computed(() => original.value && journey.amendment ? {
  amount: original.value.amount + journey.amendment.amount,
  days: original.value.days + journey.amendment.days,
} : null)
function approve() {
  if (props.change ? agreeAmendment() : agreeContract()) {
    if (locked.value) goTo(props.change ? '/delivery' : '/project')
  }
}
function next() { router.push(goTo(props.change ? '/delivery' : '/project')) }
</script>

<template>
  <div class="wrap route journey-page">
    <WorkflowHeading v-if="change" title="계약 변경 협의" summary="같은 변경안에 두 참여자가 동의하면 계약 v2가 확정됩니다." section="계약 관리" />
    <WorkflowHeading v-else title="계약 협의 및 확정" summary="개발자와 확인한 내용을 계약에 반영하고 같은 조건에 동의합니다." section="계약 관리" />
    <RolePicker />
    <ProjectNav v-if="change" />
    <div class="flow-split">
      <section class="panel workflow-panel">
        <header class="panel-heading"><span class="soft-icon"><FileText :size="20" /></span><h2>{{ change ? '기존 조건과 변경안' : '합의할 계약 조건' }}</h2><span class="status panel-status">{{ locked ? (change ? '계약 v2 확정' : '계약 v1 확정') : (change ? '현행 계약 v1' : '계약 초안') }}</span></header>
        <div v-if="change" class="flow-body">
          <div class="revision-columns">
            <div class="note-box"><h3>계약 v1 · {{ locked ? '기존 계약' : '현재 확정' }}</h3><strong>{{ formatMoney(original?.amount ?? 0) }} · {{ original?.days }}일</strong><p>납품 예정일 · {{ demoDate(original?.days ?? 0) }}</p></div>
            <div class="note-box proposed-terms"><h3>{{ locked ? '계약 v2 · 현재 확정' : '변경안 v2 · 동의 전' }}</h3><template v-if="proposed"><strong>{{ formatMoney(proposed.amount) }} · {{ proposed.days }}일</strong><p>납품 예정일 · {{ demoDate(proposed.days) }}</p><p class="amend-delta">추가 {{ formatMoney(journey.amendment?.amount ?? 0) }} · {{ journey.amendment?.days }}일 연장</p></template><p v-else>개발자가 변경 견적을 제출하면 표시됩니다.</p></div>
          </div>
          <div v-if="original && proposed" class="schedule" aria-label="변경 전후 개발 기간">
            <div class="schedule-row"><b>계약 v1</b><div class="schedule-track"><span :style="{ width: (original.days / proposed.days * 100) + '%' }"></span></div><b>{{ original.days }}일</b></div>
            <div class="schedule-row current"><b>{{ locked ? '계약 v2' : '변경안' }}</b><div class="schedule-track"><span style="width:100%"></span></div><b>{{ proposed.days }}일</b></div>
          </div>
          <div v-if="journey.amendment" class="amend-conditions"><p><b>추가되는 기능</b> {{ journey.amendment.scope }}</p><p><b>이어지는 기존 조건</b> {{ original?.features.join(' · ') }}<br>{{ original?.terms }}</p><small>납품 날짜는 시연 일정입니다.</small></div>
          <p v-else class="body-copy">사장님의 요청 · {{ journey.request }}</p>
          <form v-if="!locked && journey.role === 'developer'" class="flow-fields inset-form" @submit.prevent="submitAmendment(amendment.amount, amendment.days, amendment.scope)">
            <h3>변경 견적 작성</h3><div class="field-pair"><label class="field-label">추가 금액 (만 원)<input v-model.number="amendment.amount" type="number" min="0" max="10000" required></label><label class="field-label">추가 일수<input v-model.number="amendment.days" type="number" min="0" max="365" required></label></div>
            <label class="field-label">변경 조건<textarea v-model="amendment.scope" rows="2" required></textarea></label><button class="button outline form-button">변경 견적 제출</button>
          </form>
        </div>
        <div v-else class="flow-body">
          <dl class="facts-grid"><div><dt>계약 금액</dt><dd>{{ formatMoney(offered?.amount ?? 0) }}</dd></div><div><dt>개발 기간</dt><dd>{{ offered?.days }}일</dd></div><div><dt>납품 예정일 · 시연</dt><dd>{{ demoDate(offered?.days ?? 0) }}</dd></div></dl>
          <article class="contract-document" aria-label="계약 v1 조항">
            <div class="contract-doc-title"><div><small>계약 v1 · {{ locked ? '양측 동의 완료' : '동의할 초안' }}</small><h3>웹사이트 제작 계약서</h3></div><FileText :size="22" aria-hidden="true" /></div>
            <section><h4>1. 계약 당사자 및 개발 목적</h4><p>{{ journey.posting?.shop }}(의뢰인) · {{ developerName() }}(개발자)</p><p>{{ journey.posting?.title }}</p></section>
            <section><h4>2. 기능 범위</h4><p><b>포함</b> {{ scope.filter(([, value]) => value === 'included').map(([key]) => key).join(' · ') || '명시된 항목 없음' }}</p><p><b>제외</b> {{ scope.filter(([, value]) => value === 'excluded').map(([key]) => key).join(' · ') || '명시된 항목 없음' }}</p><p v-if="scope.some(([, value]) => value === 'unknown')"><b>확인 필요</b> {{ scope.filter(([, value]) => value === 'unknown').map(([key]) => key).join(' · ') }}</p></section>
            <section><h4>3. 검수와 지급</h4><p>의뢰인이 납품본에서 합의한 기능을 확인하고, 검수 완료 뒤 외부 지급과 개발자 수령을 기록합니다.</p></section>
            <section v-if="locked || journey.role === 'developer'"><h4>4. 추가 합의 조건</h4><p>{{ journey.terms || '의뢰인이 조건을 작성합니다.' }}</p></section>
          </article>
          <form v-if="!locked && journey.role === 'owner'" class="flow-fields inset-form" @submit.prevent="saveTerms(terms)">
            <label class="field-label">계약에 반영할 운영 조건<textarea v-model="terms" rows="3" required></textarea></label>
            <div class="button-row"><button v-if="journey.answer" class="button outline" type="button" @click="terms = journey.answer">개발자 답변 반영</button><button class="button outline">조건 초안 저장</button></div>
            <p v-if="terms.trim() !== journey.terms" class="muted">내용을 수정했어요. 저장하면 양측이 새 초안을 다시 확인합니다.</p>
          </form>
        </div>
        <footer class="flow-actions">
          <button v-if="required" class="button primary" type="button" @click="approve">{{ change ? '변경안에 동의' : '계약안에 동의' }} <ArrowRight :size="18" /></button>
          <button v-if="locked" class="button primary" type="button" @click="next">{{ change ? '납품 단계로 이동' : '프로젝트에서 확인' }} <ArrowRight :size="18" /></button>
        </footer>
      </section>
      <aside class="panel workflow-panel">
        <header class="panel-heading"><span class="soft-icon neutral"><Handshake :size="20" /></span><h2>참여자 동의</h2></header>
        <div class="flow-body">
          <div class="agreement-item"><span>레스토랑 사장님</span><span class="tone" :data-tone="agreement.owner ? 'included' : 'unknown'">{{ agreement.owner ? '동의 완료' : '동의 대기' }}</span></div>
          <div class="agreement-item"><span>선택한 개발자</span><span class="tone" :data-tone="agreement.developer ? 'included' : 'unknown'">{{ agreement.developer ? '동의 완료' : '동의 대기' }}</span></div>
          <div v-if="change" class="info-line"><FileCheck2 :size="18" />{{ locked ? 'v2에 맞춰 납품과 검수를 진행합니다.' : '변경 확정 전 납품과 개발의 기준은 v1입니다.' }}</div>
          <div v-else class="questions-area">
            <h3><MessageSquare :size="17" /> 계약 전 문의</h3>
            <p v-if="journey.question" class="quote-line">{{ journey.question }}</p>
            <p v-if="journey.answer" class="quote-line answer">{{ journey.answer }}</p>
            <form v-if="!locked && journey.role === 'owner'" class="flow-fields" @submit.prevent="askQuestion(question)"><label class="field-label">개발자에게 질문<textarea v-model="question" rows="2" required></textarea></label><button class="button outline form-button">질문 남기기</button></form>
            <form v-else-if="!locked && journey.question" class="flow-fields" @submit.prevent="answerQuestion(answer)"><label class="field-label">개발자 답변<textarea v-model="answer" rows="2" required></textarea></label><button class="button outline form-button">조건 답변 제출</button></form>
          </div>
        </div>
      </aside>
    </div>
    <p v-if="journey.error" class="error flow-error" role="alert">{{ journey.error }}</p>
  </div>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ArrowRight, FileCheck2, History, MessageSquare } from 'lucide-vue-next'
import { formatMoney } from '../studio-content'
import { goTo, journey, latestContract, participant, shareUpdate } from './journey'
import RolePicker from './RolePicker.vue'
import WorkflowHeading from './WorkflowHeading.vue'
import ProjectNav from './ProjectNav.vue'
import ProjectTimeline from './ProjectTimeline.vue'
import { demoDate, demoStart } from './timeline'

const router = useRouter()
const contract = computed(() => latestContract())
const update = ref('손님용 메뉴 페이지를 만들고 예약 신청과 점주 승인 화면을 연결하고 있어요.')
function continueToChange() { router.push(goTo('/analysis')) }
const canDeliver = computed(() => journey.role === 'developer' && participant() && !!contract.value && !journey.deliveries.length && (!journey.request || contract.value.version === 2))
</script>

<template>
  <div class="wrap route journey-page">
    <WorkflowHeading title="프로젝트 관리" summary="지금 적용되는 계약과 개발자가 공유한 진행 내용을 한곳에서 확인합니다." section="프로젝트" />
    <RolePicker />
    <section class="project-band flow-band project-summary" aria-label="프로젝트 요약">
      <div><p>{{ journey.complete ? '완료' : journey.accepted ? '지급 단계' : journey.deliveries.length ? '검수 단계' : '개발 진행 중' }}</p><h2>{{ journey.posting?.title }}</h2></div>
      <dl class="summary-facts">
        <div><dt>확정 계약</dt><dd>v{{ contract?.version }}</dd></div><div><dt>개발 시작일</dt><dd>{{ demoStart }}</dd></div><div><dt>예정 납품일</dt><dd data-testid="confirmed-delivery">{{ demoDate(contract?.days ?? 0) }}</dd></div><div><dt>확정 계약 금액</dt><dd>{{ formatMoney(contract?.amount ?? 0) }}</dd></div>
      </dl>
    </section>
    <ProjectNav />
    <div class="flow-split schedule-split">
      <div class="project-work">
        <ProjectTimeline />
        <div class="flow-actions project-task-actions">
          <template v-if="contract?.version === 1 && journey.role === 'owner' && !journey.deliveries.length">
            <RouterLink class="button outline" :to="'/delivery'" @click="goTo('/delivery')">현재 계약으로 납품 진행</RouterLink>
            <button class="button primary" type="button" @click="continueToChange">기능 추가를 요청하기 <ArrowRight :size="17" /></button>
          </template>
          <RouterLink v-if="canDeliver && journey.unlocked < 10" class="button outline" to="/delivery" @click="goTo('/delivery')">납품 준비 열기</RouterLink>
          <RouterLink v-if="journey.unlocked >= 10" class="button outline" to="/delivery">납품 기록 보기</RouterLink>
        </div>
      </div>
      <aside class="panel workflow-panel">
        <header class="panel-heading"><span class="soft-icon neutral"><History :size="20" /></span><h2>프로젝트 기록</h2></header>
        <div class="flow-body">
          <ul class="activity-list">
            <li v-for="revision in journey.revisions" :key="revision.version"><b>계약 v{{ revision.version }} · 양측 동의</b><p>{{ formatMoney(revision.amount) }} · {{ revision.days }}일</p></li>
            <li v-for="(message, index) in journey.updates" :key="index"><b>개발자 진행 공유</b><p>{{ message }}</p></li>
            <li v-if="journey.request && participant()"><b>{{ contract?.version === 2 ? '변경 계약 반영' : journey.amendment ? '변경안 동의 대기' : '변경 요청 접수' }}</b><p>{{ journey.request }}</p><RouterLink to="/analysis">요청과 검토 의견 확인</RouterLink></li>
            <li v-if="journey.accepted"><b>납품 검수 완료</b><p>계약 v{{ contract?.version }} · 납품본 {{ journey.deliveries.at(-1)?.version }}</p></li>
          </ul>
          <div class="project-scope"><h3><FileCheck2 :size="17" /> 확정 계약의 작업 범위</h3><p>{{ contract?.features.join(' · ') }}</p><p>{{ contract?.terms }}</p><p v-if="contract?.reminder">{{ contract.reminder }}</p></div>
          <form v-if="journey.role === 'developer' && !journey.complete" class="flow-fields" @submit.prevent="shareUpdate(update)"><label class="field-label"><span><MessageSquare :size="16" /> 진행 내용</span><textarea v-model="update" rows="3" required></textarea></label><button class="button outline form-button">진행 내용 공유</button></form>
        </div>
      </aside>
    </div>
    <p v-if="journey.error" class="error flow-error" role="alert">{{ journey.error }}</p>
  </div>
</template>

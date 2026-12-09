<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { CheckCircle2, ClipboardCheck, Wallet } from 'lucide-vue-next'
import { formatMoney } from '../studio-content'
import { amountFor, finishProject, journey, latestContract, latestDelivery, recordPayment, respondPayment } from './journey'
import RolePicker from './RolePicker.vue'
import WorkflowHeading from './WorkflowHeading.vue'
import ProjectNav from './ProjectNav.vue'

const total = computed(() => latestContract()?.amount ?? 0)
const paid = computed(() => amountFor('confirmed'))
const waiting = computed(() => amountFor('pending'))
const recorded = computed(() => paid.value + waiting.value)
const remaining = computed(() => total.value - recorded.value)
const canFinish = computed(() => journey.accepted && paid.value === total.value && waiting.value === 0)
const amount = ref(remaining.value)
const method = ref('계좌 이체 · 시연')
watch(remaining, value => { amount.value = value })
const labels = { pending: '수령 확인 대기', confirmed: '수령 확인 완료', disputed: '지급 확인 필요' }
</script>

<template>
  <div class="wrap route journey-page">
    <WorkflowHeading :title="journey.complete ? '프로젝트 완료' : '지급 및 수령 기록'" summary="검수가 끝난 계약의 지급 기록과 개발자의 수령 확인을 관리합니다." section="프로젝트" />
    <RolePicker />
    <section class="project-band flow-band">
      <div><p>{{ journey.complete ? '외주 거래 완료' : '납품 검수 완료' }}</p><h2>{{ journey.posting?.title }}</h2></div>
      <div class="project-facts"><div><ClipboardCheck :size="17" /><span>계약 <b>v{{ latestContract()?.version }}</b></span></div><div><span>납품본 <b>{{ latestDelivery()?.version }}</b></span></div></div>
    </section>
    <ProjectNav />
    <div class="flow-split">
      <section class="panel workflow-panel">
        <header class="panel-heading"><span class="soft-icon"><Wallet :size="20" /></span><h2>지급 내역</h2></header>
        <div class="flow-body">
          <dl class="facts-grid payment-facts settlement-totals"><div><dt>확정 계약금</dt><dd>{{ formatMoney(total) }}</dd></div><div><dt>지급 기록액</dt><dd>{{ formatMoney(recorded) }}</dd></div><div><dt>수령 확인액</dt><dd>{{ formatMoney(paid) }}</dd></div><div class="outstanding"><dt>남은 지급액</dt><dd>{{ formatMoney(remaining) }}</dd></div></dl>
          <p class="settlement-note">수령 확인 대기 {{ formatMoney(waiting) }} · 외부에서 지급한 내역을 기록합니다.</p>
          <div v-if="!journey.payments.length" class="info-line">아직 저장한 지급 내역이 없어요.</div>
          <ol v-else class="payment-list">
            <li v-for="(payment, index) in journey.payments" :key="index">
              <div><b>{{ formatMoney(payment.amount) }}</b><p>{{ payment.method }}</p></div>
              <span class="tone" :data-tone="payment.status === 'confirmed' ? 'included' : 'unknown'">{{ labels[payment.status] }}</span>
              <div v-if="journey.role === 'developer' && payment.status === 'pending'" class="button-row"><button class="button outline" type="button" @click="respondPayment(index, 'disputed')">내역이 달라요</button><button class="button primary" type="button" @click="respondPayment(index, 'confirmed')">수령 확인</button></div>
            </li>
          </ol>
        </div>
        <footer v-if="!journey.complete && canFinish && journey.role === 'owner'" class="flow-actions"><button class="button primary" type="button" @click="finishProject">프로젝트 완료 기록</button></footer>
      </section>
      <aside class="panel workflow-panel">
        <header class="panel-heading"><span class="soft-icon neutral"><CheckCircle2 :size="20" /></span><h2>{{ journey.complete ? '완료 내역' : '지급 기록 추가' }}</h2></header>
        <div v-if="journey.complete" class="flow-body">
          <h3>검수와 수령 확인 완료</h3><p>계약 v{{ latestContract()?.version }} · 납품본 {{ latestDelivery()?.version }} · {{ formatMoney(paid) }} 전액 수령 확인</p><p>확정 계약과 작업 이력은 프로젝트에서 다시 볼 수 있습니다.</p>
          <RouterLink class="button outline" to="/project">프로젝트 이력 보기</RouterLink>
        </div>
        <form v-else-if="journey.role === 'owner' && remaining > 0" @submit.prevent="recordPayment(amount, method)">
          <div class="flow-body flow-fields">
            <p>추가 기록 가능 · {{ formatMoney(remaining) }}</p>
            <label class="field-label">지급한 금액 (만 원)<input v-model.number="amount" type="number" min="1" :max="remaining" required></label>
            <label class="field-label">지급 방식<input v-model="method" required></label><p class="muted">이 시연에는 지급 기록만 저장됩니다.</p>
          </div>
          <footer class="flow-actions"><button class="button primary">지급 기록 저장</button></footer>
        </form>
        <div v-else class="flow-body"><p>{{ journey.role === 'developer' ? '입금과 일치하는 내역을 선택해 수령을 확인합니다.' : '개발자가 기록된 내역을 수령 확인하면 합계에 반영됩니다.' }}</p></div>
        <ul class="close-checks" aria-label="프로젝트 완료 조건"><li><CheckCircle2 :size="16" /> 납품 검수 완료</li><li :class="{ ready: canFinish }"><CheckCircle2 :size="16" /> {{ canFinish ? '계약금 전액 수령 확인 완료' : '계약금 전액 수령 확인 대기' }}</li></ul>
      </aside>
    </div>
    <p v-if="journey.error" class="error flow-error" role="alert">{{ journey.error }}</p>
  </div>
</template>

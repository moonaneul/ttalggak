<script setup lang="ts">
import { computed } from 'vue'
import type { ConfirmedVersion, Proposal } from './intake-api'
import { labels, termInputs, won, environmentNote } from './contract-format'
const props = defineProps<{ proposal: Proposal | ConfirmedVersion; current?: boolean; copy?: boolean }>()
const itemTitles = computed(() => new Map(
  props.proposal.contract.items.map(item => [item.requirementId, item.title ?? item.name]),
))
const scheduleLabels: Record<string,string> = {
  taxType: '세금 기준', startMode: '착수 방식', startDate: '착수일', deliveryDueDate: '납품 예정일',
  reviewDays: '검수 기간(일)', recheckDays: '재검수 기간(일)', reviewStartRule: '검수 기산점', explicitReviewDate: '검수 시작일',
}
function scheduleValue(name: string, value: string | number) {
  if (name === 'taxType') return labels[String(value) + '_TAX'] ?? labels[value] ?? value
  return labels[value] ?? value
}
function dateTime(value: string) {
  return new Date(value).toLocaleString('ko-KR', { timeZone: 'Asia/Seoul' })
}
function decisionActor(proposal: Proposal | ConfirmedVersion, actorId: string) {
  const { clientId, developerId } = proposal.contract.parties
  if (actorId === clientId) return '의뢰인 #' + actorId
  if (actorId === developerId) return '개발자 #' + actorId
  return '회원 #' + actorId
}
</script>

<template>
  <h2 v-if="'versionNo' in proposal">{{ current ? '현행 계약' : '확정 계약' }} v{{ proposal.versionNo }}</h2>
  <h2 v-else>전체 계약안</h2>
  <p>의뢰인 회원 #{{ proposal.contract.parties.clientId }} · 개발자 회원 #{{ proposal.contract.parties.developerId }}</p>
  <p>{{ 'status' in proposal ? labels[proposal.status] ?? proposal.status : '확정' }} · {{ won(proposal.contract.amountWon) }} · 작업 기간 {{ proposal.contract.durationDays }}일</p>
  <p v-if="'confirmedAt' in proposal">확정 시각 <time :datetime="proposal.confirmedAt">{{ dateTime(proposal.confirmedAt) }}</time> (한국 시간)</p>
  <p v-if="'expiresAt' in proposal && proposal.expiresAt">응답 기한 {{ dateTime(proposal.expiresAt) }} (한국 시간)</p>
  <h3>작업 범위</h3>
  <ul><li v-for="item in proposal.contract.items" :key="item.requirementId">
    {{ labels[item.scopeType] }} · <strong>{{ item.title ?? item.name }}</strong> · {{ item.description }}
  </li></ul>
  <h3>일정과 계약 조건</h3>
  <dl>
    <template v-for="(label,name) in scheduleLabels" :key="name">
      <template v-if="proposal.contract.scheduleAndReview[name] !== null && proposal.contract.scheduleAndReview[name] !== undefined">
        <dt>{{ label }}</dt><dd>{{ scheduleValue(name, proposal.contract.scheduleAndReview[name]!) }}</dd>
      </template>
    </template>
    <template v-for="{key,label} in termInputs" :key="key">
      <template v-if="proposal.contract.terms.supplement?.[key]"><dt>{{ label }}</dt><dd>{{ proposal.contract.terms.supplement?.[key] }}</dd></template>
    </template>
  </dl>
  <h3>지급 계획</h3>
  <ul><li v-for="item in proposal.contract.payments" :key="item.sequenceNo">
    {{ won(item.amount) }} · {{ item.conditionText }}<template v-if="item.dueDate"> · 약정 지급일 {{ item.dueDate }}</template>
  </li></ul>
  <h3>검수 기준</h3>
  <ul><li v-for="item in proposal.contract.criteria" :key="item.id">
    <strong>{{ itemTitles.get(item.requirementId) }}</strong> · {{ labels[item.inspectorType] }}
    <div>{{ item.method }} · {{ item.expectedResult }}<template v-if="environmentNote(item.environmentJson)"> · {{ environmentNote(item.environmentJson) }}</template> <small v-if="item.isRequired">필수</small></div>
  </li></ul>
  <details class="contract-source"><summary>{{ 'versionNo' in proposal ? '확정 계약 원문' : '계약안 저장 원문' }}</summary><pre>{{ JSON.stringify(proposal.sourceContract ?? proposal.contract, null, 2) }}</pre></details>
  <component :is="copy ? 'section' : 'details'">
    <h3 v-if="copy">계약 해시와 양측 동의 기록</h3>
    <summary v-else>{{ 'versionNo' in proposal ? '계약 해시와 양측 동의 기록' : '계약안 식별 정보와 응답 기록' }}</summary>
    <p>계약 해시 <code>{{ proposal.snapshotHash }}</code></p>
    <p v-for="(item,index) in proposal.decisions" :key="index">
      {{ labels[item.action] ?? item.action }} · {{ decisionActor(proposal, item.actorId) }} · <time :datetime="item.createdAt">{{ dateTime(item.createdAt) }}</time> (한국 시간)
    </p>
  </component>
</template>

<style scoped>
h2, h3, p, ul, dl { margin: 0; }
dl { display: grid; grid-template-columns: minmax(6.25rem, max-content) 1fr; gap: .3rem .6rem; }
dd { margin: 0; white-space: pre-wrap; }
pre { overflow: auto; max-height: 18rem; white-space: pre-wrap; overflow-wrap: anywhere; }
</style>

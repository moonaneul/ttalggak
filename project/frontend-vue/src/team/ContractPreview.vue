<script setup lang="ts">
import type { ConfirmedVersion, Proposal } from './intake-api'
import { labels, termInputs, won, environmentNote } from './contract-format'
defineProps<{ proposal: Proposal | ConfirmedVersion }>()
const scheduleLabels: Record<string,string> = {
  taxType: '세금 기준', startMode: '착수 방식', startDate: '착수일', deliveryDueDate: '납품 예정일',
  reviewDays: '검수 기간(일)', recheckDays: '재검수 기간(일)', reviewStartRule: '검수 기산점', explicitReviewDate: '검수 시작일',
}
function scheduleValue(name: string, value: string | number) {
  if (name === 'taxType') return labels[String(value) + '_TAX'] ?? labels[value] ?? value
  return labels[value] ?? value
}
</script>

<template>
  <h2 v-if="'versionNo' in proposal">확정 계약 v{{ proposal.versionNo }}</h2>
  <h2 v-else>전체 계약안</h2>
  <p>의뢰인 회원 #{{ proposal.contract.parties.clientId }} · 개발자 회원 #{{ proposal.contract.parties.developerId }}</p>
  <p>{{ 'status' in proposal ? labels[proposal.status] ?? proposal.status : '확정' }} · {{ won(proposal.contract.amountWon) }} · 작업 기간 {{ proposal.contract.durationDays }}일</p>
  <p v-if="'expiresAt' in proposal && proposal.expiresAt">응답 기한 {{ new Date(proposal.expiresAt).toLocaleString('ko-KR', { timeZone:'Asia/Seoul' }) }} (한국 시간)</p>
  <ul><li v-for="item in proposal.contract.items" :key="item.requirementId">
    {{ labels[item.scopeType] }} · <strong>{{ item.title ?? item.name }}</strong> · {{ item.description }}
  </li></ul>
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
  <ul><li v-for="item in proposal.contract.payments" :key="item.sequenceNo">
    {{ won(item.amount) }} · {{ item.conditionText }}<template v-if="item.dueDate"> · 약정 지급일 {{ item.dueDate }}</template>
  </li></ul>
  <h3>검수 기준</h3>
  <ul><li v-for="item in proposal.contract.criteria" :key="item.id">
    <strong>{{ proposal.contract.items.find(row => row.requirementId === item.requirementId)?.name }}</strong> · {{ labels[item.inspectorType] }}
    <div>{{ item.method }} · {{ item.expectedResult }}<template v-if="environmentNote(item.environmentJson)"> · {{ environmentNote(item.environmentJson) }}</template> <small v-if="item.isRequired">필수</small></div>
  </li></ul>
  <details><summary>{{ 'versionNo' in proposal ? '확정 계약 원문' : '계약안 저장 원문' }}</summary><pre>{{ JSON.stringify(proposal.contract, null, 2) }}</pre></details>
  <details><summary>{{ 'versionNo' in proposal ? '계약 해시와 양측 동의 기록' : '계약안 식별 정보와 응답 기록' }}</summary>
    <p>계약안 해시 <code>{{ proposal.snapshotHash }}</code></p>
    <p v-for="(item,index) in proposal.decisions" :key="index">
      {{ labels[item.action] ?? item.action }} · {{ item.actorId }} · {{ new Date(item.createdAt).toLocaleString('ko-KR', { timeZone:'Asia/Seoul' }) }}
    </p>
  </details>
</template>

<style scoped>
h2, h3, p, ul, dl { margin: 0; }
dl { display: grid; grid-template-columns: minmax(6.25rem, max-content) 1fr; gap: .3rem .6rem; }
dd { margin: 0; white-space: pre-wrap; }
pre { overflow: auto; max-height: 18rem; white-space: pre-wrap; overflow-wrap: anywhere; }
</style>

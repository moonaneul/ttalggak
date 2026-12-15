<script setup lang="ts">
import type { ConfirmedVersion, Proposal } from './intake-api'
import { labels, termInputs, won, environmentNote } from './contract-format'
const props = defineProps<{ proposal: Proposal | ConfirmedVersion }>()
function requirementLabel(id: string) {
  const item = props.proposal.contract.items.find(row => row.requirementId === id)
  return item?.title ?? item?.name ?? ('요구사항 #' + id)
}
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
  <p class="contract-summary">{{ 'status' in proposal ? labels[proposal.status] ?? proposal.status : '확정' }} · {{ won(proposal.contract.amountWon) }} · 작업 기간 {{ proposal.contract.durationDays }}일</p>
  <p v-if="'expiresAt' in proposal && proposal.expiresAt">응답 기한 {{ new Date(proposal.expiresAt).toLocaleString('ko-KR', { timeZone:'Asia/Seoul' }) }} (한국 시간)</p>
  <h3>계약 작업 범위</h3>
  <ul class="scope-list"><li v-for="item in proposal.contract.items" :key="item.requirementId">
    <span class="badge">{{ labels[item.scopeType] }}</span>
    <strong>{{ item.title ?? item.name }}</strong>
    <p class="preserve">{{ item.description }}</p>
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
  <h3 v-if="proposal.contract.payments.length">지급 일정</h3>
  <ul class="payment-terms"><li v-for="item in proposal.contract.payments" :key="item.sequenceNo">
    {{ won(item.amount) }} · {{ item.conditionText }}<template v-if="item.dueDate"> · 약정 지급일 {{ item.dueDate }}</template>
  </li></ul>
  <h3>검수 기준</h3>
  <ul class="scope-list"><li v-for="item in proposal.contract.criteria" :key="item.id">
    <strong>{{ requirementLabel(item.requirementId) }}</strong> · {{ labels[item.inspectorType] }}
    <small v-if="item.isRequired" class="badge">필수</small>
    <dl>
      <dt>확인 방법</dt><dd>{{ item.method }}</dd>
      <dt>기대 결과</dt><dd>{{ item.expectedResult }}</dd>
      <template v-if="environmentNote(item.environmentJson)">
        <dt>환경</dt><dd>{{ environmentNote(item.environmentJson) }}</dd>
      </template>
    </dl>
  </li></ul>
  <details><summary>{{ 'versionNo' in proposal ? '확정 계약 원문' : '계약안 저장 원문' }}</summary><pre tabindex="0">{{ JSON.stringify(proposal.contract, null, 2) }}</pre></details>
  <details><summary>{{ 'versionNo' in proposal ? '계약 해시와 양측 동의 기록' : '계약안 식별 정보와 응답 기록' }}</summary>
    <p>계약안 해시 <code>{{ proposal.snapshotHash }}</code></p>
    <p v-for="(item,index) in proposal.decisions" :key="index">
      {{ labels[item.action] ?? item.action }} · {{ item.actorId }} · {{ new Date(item.createdAt).toLocaleString('ko-KR', { timeZone:'Asia/Seoul' }) }}
    </p>
  </details>
</template>

<style scoped>
h2, h3, p, ul, dl { margin: 0; }
h3 { padding-top: 14px; border-top: 1px solid var(--line); font-size: 17px; }
.contract-summary { padding: 16px; border-radius: 9px; background: var(--blue-light); color: var(--blue-dark); font-weight: 700; }
.scope-list { display: grid; gap: 12px; padding: 0; list-style: none; grid-template-columns: repeat(auto-fit, minmax(min(100%,320px), 1fr)); }
.scope-list li { min-width: 0; background: var(--soft); border-radius: 10px; padding: 16px; overflow-wrap: anywhere; }
.scope-list li > :is(dl,p) { margin-top: 9px; }
.scope-list .badge { background: var(--paper); margin-inline-end: 6px; }
.payment-terms { padding-inline-start: 20px; white-space: pre-wrap; }
dl { display: grid; grid-template-columns: minmax(0, min(36%, 10rem)) minmax(0, 1fr); gap: .6rem 1rem; }
dt { color: var(--muted); font-size: 14px; }
.scope-list dl { grid-template-columns: 5em minmax(0, 1fr); }
@media(max-width:480px) {
  dl, .scope-list dl { grid-template-columns: minmax(0, 1fr); gap: 4px; }
  dd + dt { margin-top: 8px; }
}
dd { margin: 0; white-space: pre-wrap; }
pre { overflow: auto; max-height: 18rem; white-space: pre-wrap; overflow-wrap: anywhere; }
</style>

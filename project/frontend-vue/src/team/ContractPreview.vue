<script setup lang="ts">
import { displayName, displayText } from "./display-label"
import { computed, ref, watch } from 'vue'
import { useAuthStore } from './auth-store'
import { myProject, type DashboardProject } from './policy-api'
import type { ConfirmedVersion, Proposal } from './intake-api'
import { labels, termInputs, won, environmentNote } from './contract-format'
const props = defineProps<{ proposal: Proposal | ConfirmedVersion; current?: boolean; copy?: boolean }>()
const auth = useAuthStore()
const project = ref<DashboardProject>()
// Display-only names. The signed snapshot identifies the parties by member ID.
watch(() => [props.proposal.workspaceId, auth.member?.memberId] as const, async ([id, memberId], _, onCleanup) => {
  project.value = undefined
  if (!id || !memberId) return
  let active = true
  onCleanup(() => { active = false })
  const result = await myProject(id).catch(() => undefined)
  if (active) project.value = result
}, { immediate:true })
function nickname(id:string) {
  if (auth.member?.memberId === id) return auth.member.nickname
  return project.value?.counterpartId === id ? project.value.counterpartNickname : undefined
}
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
  <article class="contract-sheet" :class="{ copy }">
    <header>
      <div class="folio">
        <strong>딸깍　/　개발 용역</strong>
        <span v-if="'versionNo' in proposal">{{ current ? '현재 계약' : '확정 계약' }}　제 {{ proposal.versionNo }} 판</span>
        <span v-else>{{ labels[proposal.status] ?? '검토 중' }}</span>
      </div>
      <h2>{{ 'versionNo' in proposal ? '개발 용역 계약서' : '개발 용역 계약안' }}</h2>
      <p v-if="'confirmedAt' in proposal">체결일　{{ dateTime(proposal.confirmedAt) }}</p>
      <p v-else-if="proposal.expiresAt">응답 기한　{{ dateTime(proposal.expiresAt) }}</p>
    </header>
    <dl class="parties">
      <div><dt>의뢰인</dt><dd>회원 {{ proposal.contract.parties.clientId }}<small v-if="nickname(proposal.contract.parties.clientId)">현재 닉네임 · {{ displayName(nickname(proposal.contract.parties.clientId)) }}</small></dd></div>
      <div><dt>개발자</dt><dd>회원 {{ proposal.contract.parties.developerId }}<small v-if="nickname(proposal.contract.parties.developerId)">현재 닉네임 · {{ displayName(nickname(proposal.contract.parties.developerId)) }}</small></dd></div>
    </dl>
    <section>
      <h3>제1조　계약 금액과 기간</h3>
      <dl class="prices">
        <div><dt>총 계약 금액</dt><dd>{{ won(proposal.contract.amountWon) }}</dd></div>
        <div><dt>작업 기간</dt><dd>{{ proposal.contract.durationDays }}일</dd></div>
      </dl>
      <dl class="clauses">
        <template v-for="(label,name) in scheduleLabels" :key="name">
          <div v-if="proposal.contract.scheduleAndReview[name] != null">
            <dt>{{ label }}</dt><dd>{{ scheduleValue(name, proposal.contract.scheduleAndReview[name]!) }}</dd>
          </div>
        </template>
      </dl>
    </section>
    <section>
      <h3>제2조　작업 범위</h3>
      <div class="clause" v-for="(item,index) in proposal.contract.items" :key="item.requirementId">
        <strong>{{ index+1 }}. {{ displayText(item.title ?? item.name) }}</strong>
        <span class="scope-note">({{ labels[item.scopeType] }})</span>
        <p>{{ displayText(item.description) }}</p>
      </div>
    </section>
    <section>
      <h3>제3조　지급 계획</h3>
      <table class="payment-plan" aria-label="회차별 지급 계획">
        <thead><tr><th scope="col">회차</th><th scope="col">지급 조건</th><th scope="col">약정 지급일</th><th scope="col">금액</th></tr></thead>
        <tbody><tr v-for="item in proposal.contract.payments" :key="item.sequenceNo">
          <th scope="row">{{ item.sequenceNo }}차</th>
          <td data-label="지급 조건">{{ item.conditionText }}</td>
          <td data-label="약정 지급일">{{ item.dueDate || '미지정' }}</td>
          <td data-label="금액">{{ won(item.amount) }}</td>
        </tr></tbody>
      </table>
    </section>
    <section>
      <h3>제4조　검수 기준</h3>
      <div class="clause" v-for="item in proposal.contract.criteria" :key="item.id">
        <strong>{{ itemTitles.get(item.requirementId) }}</strong>
        <span class="scope-note">{{ item.isRequired ? '필수' : '선택' }}</span>
        <dl class="clauses">
          <div><dt>검수 담당</dt><dd>{{ labels[item.inspectorType] }}</dd></div>
          <div><dt>확인 방법</dt><dd>{{ item.method }}</dd></div>
          <div><dt>통과 기준</dt><dd>{{ displayText(item.expectedResult) }}</dd></div>
          <div v-if="environmentNote(item.environmentJson)"><dt>검수 환경</dt><dd>{{ displayText(environmentNote(item.environmentJson)) }}</dd></div>
        </dl>
      </div>
    </section>
    <section v-if="termInputs.some(t=>proposal.contract.terms.supplement?.[t.key])">
      <h3>제5조　세부 약정</h3>
      <dl class="clauses">
        <template v-for="{key,label} in termInputs" :key="key">
          <div v-if="proposal.contract.terms.supplement?.[key]"><dt>{{ label }}</dt><dd>{{ proposal.contract.terms.supplement[key] }}</dd></div>
        </template>
      </dl>
    </section>
    <footer v-if="proposal.decisions.length">
      <h3>당사자 확인 기록</h3>
      <div v-for="(item,index) in proposal.decisions" :key="index">
        <strong>{{ decisionActor(proposal,item.actorId) }}</strong>
        <span>{{ labels[item.action] ?? '응답' }}</span>
        <time :datetime="item.createdAt">{{ dateTime(item.createdAt) }}</time>
      </div>
    </footer>
  </article>
</template>

<style scoped>
.contract-sheet { width:100%; max-width:850px; margin:0 auto; background:white; color:var(--ink); padding:clamp(16px,4vw,50px); border:1px solid var(--border); box-shadow:0 6px 24px #19213308; line-height:1.7; overflow-wrap:anywhere; font-size:15px; }
.contract-sheet :is(h2,h3,p,dl,dd) { margin:0; }
.folio,footer div { display:flex; flex-wrap:wrap; align-items:center; gap:8px 18px; font-size:14px; }
.folio { justify-content:space-between; border-top:3px solid; padding-top:10px; }
header { text-align:center; }
.contract-sheet h2 { margin:34px 0 10px; font:700 clamp(21px,3vw,30px)/1.4 'AppleMyungjo','Batang',serif; letter-spacing:.08em; }
.contract-sheet h3 { font-size:17px; border-bottom:1px solid var(--ink); padding:0 0 9px; margin:30px 0 12px; break-after:avoid; }
header p,dt,time { color:var(--muted); font-size:14px; }
.contract-sheet .parties,.prices { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:10px; }
.contract-sheet .parties { margin:22px 0 6px; text-align:center; }
.prices { background:var(--soft); padding:12px 16px; }
.prices dd { font-size:19px; font-weight:750; }
.clauses div { display:grid; grid-template-columns:minmax(105px,24%) 1fr; gap:8px; padding:9px 0; }
.clause,.clauses div,.prices,.parties,footer { break-inside:avoid; }
.clause + .clause,.clauses div + div { border-top:1px solid var(--border); }
.clause { padding:9px 0; }
.clause .badge { margin-inline-start:10px; }
.clause p,.clauses dd { white-space:pre-wrap; }
.clause p { margin-top:6px; }
footer time { margin-left:auto; }
footer div { padding:9px 0; }
@media(max-width:560px){.clauses div { grid-template-columns:1fr; gap:2px; }.prices {grid-template-columns:1fr;} }
@media print { .contract-sheet { box-shadow:none; border:0; max-width:none; padding:0; font-size:10.5pt; } .contract-sheet h2 { margin-top:16pt; } }
.team-app .contract-sheet { font-family:"AppleMyungjo","KoPub Batang","Noto Serif KR","Batang","바탕",serif; line-height:1.9; letter-spacing:0; font-variant-numeric:tabular-nums; }
.team-app .contract-sheet :is(h2,h3,h4,dt,dd,p,strong) { font-family:inherit; }
.team-app .contract-sheet > header { text-align:center; }
.team-app .contract-sheet h2 { font-size:clamp(22px,3.2vw,32px); letter-spacing:.1em; }
.team-app .contract-sheet h3 { margin-block:32px 14px; padding-bottom:9px; border-bottom:1px solid #8a8f98; }
.team-app .contract-sheet :is(.prices,.parties) > div { border-radius:0; background:transparent; border:0; border-block:1px solid #c3c7cf; }
.team-app .contract-sheet .clauses > div { padding-block:9px; }
.team-app .contract-sheet .folio { text-align:left; font-family:inherit; }
@media print { .team-app .contract-sheet {color:#000;line-height:1.65;} .team-app .contract-sheet h2 {font-size:19pt;} }
.scope-note { margin-left:8px; font-size:.94em; color:#444; }
.payment-plan { width:100%; border-collapse:collapse; table-layout:fixed; font-size:15px; line-height:1.65; border-block:1px solid #555; }
.payment-plan :is(th,td) { text-align:left; padding:12px 8px; vertical-align:top; overflow-wrap:anywhere; white-space:pre-wrap; }
.payment-plan thead { background:#f4f4f4; }
.payment-plan tr + tr, .payment-plan tbody { border-top:1px solid #ccc; }
.payment-plan th:first-child { width:13%; }
.payment-plan th:nth-child(3) { width:24%; }
.payment-plan :is(th,td):last-child { text-align:right; width:26%; font-variant-numeric:tabular-nums; font-weight:700; }
.contract-sheet { container-type:inline-size; }
@container (max-width:550px) {
  .payment-plan, .payment-plan tbody, .payment-plan tr { display:block; }
  .payment-plan thead { display:none; }
  .payment-plan th:first-child { display:block; width:100%; background:#f4f4f4; }
  .payment-plan td,.payment-plan td:last-child { width:100%; display:grid; grid-template-columns:86px 1fr; gap:10px; text-align:left; padding-block:8px; }
  .payment-plan td::before { content:attr(data-label); font-weight:500; color:#555; }
}
.parties dd small { display:block; font:inherit; font-size:14px; color:var(--muted); overflow-wrap:anywhere; }
@media print { .parties dd small { display:none; } }
</style>

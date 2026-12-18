<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue'
import { onBeforeRouteLeave, onBeforeRouteUpdate, useRoute } from 'vue-router'
import { useAuthStore } from '../auth-store'
import { ArrowLeft, ArrowRight, CircleCheck, CircleHelp, RefreshCw, Search, Sparkles } from 'lucide-vue-next'
import ResponseHours from './ResponseHours.vue'
import PersonMark from '../PersonMark.vue'
import { useCandidateReturn } from './useCandidateReturn'
import { applicationLabels } from '../recruitment'
import { supportRequestLabels } from './matching-api'
import { useRecommendations } from './useRecommendations'

const auth = useAuthStore()
const id = String(useRoute().params.id)
const { posting, result, checking, policy, consent, canManage, busy, pending, error, notice, hasSent, reload, start, revoke, manualProfile, findDeveloper, invite } = useRecommendations(id)
const recipient = ref('')
const message = ref('')
const lookup = ref('')
const manualMessage = ref('')
const candidateHours = ref<number | ''>(48)
const manualHours = ref<number | ''>(48)
const manualField = ref<HTMLTextAreaElement>()
const candidateDraft = computed(() => !!(auth.member && recipient.value && (message.value.trim() || candidateHours.value !== 48) && !hasSent(recipient.value)))
const directDraft = computed(() => !!(auth.member && lookup.value && (manualMessage.value.trim() || manualHours.value !== 48) && !hasSent(lookup.value)))
const dirty = computed(() => candidateDraft.value || directDraft.value)

// Keep drafts in this component only. Neither history nor browser storage should
// retain an invitation after a change of account, permission or recipient.
function preventUnload(e: BeforeUnloadEvent) {
  if (!dirty.value) return
  e.preventDefault()
  e.returnValue = true
}
watch(dirty, (active, _, cleanup) => {
  if (!active) return
  window.addEventListener('beforeunload', preventUnload)
  cleanup(() => window.removeEventListener('beforeunload', preventUnload))
})
function confirmDiscard(action: string, directOnly = false) {
  if (!(directOnly ? directDraft.value : dirty.value)) return true
  if (window.confirm('작성 중인 지원 요청이 사라져요. ' + action)) return true
  const direct = directOnly || !candidateDraft.value
  if (!direct && !matches.value.some(row => row.memberId === recipient.value)) resetFilters()
  nextTick(() => {
    const field = direct ? manualField.value : document.getElementById('invite-' + recipient.value)
    field?.focus()
  })
  return false
}
// Register before the portfolio return hook so cancellation does not save a
// return position for a visit that never happened.
const allowNavigation = () => confirmDiscard('이 화면을 떠날까요?')
onBeforeRouteLeave(allowNavigation)
onBeforeRouteUpdate(allowNavigation)
function editLookup(event: Event) {
  const input = event.target as HTMLInputElement
  const value = input.value.trim()
  if (value === lookup.value) return
  if (!confirmDiscard('다른 개발자 ID를 입력할까요?', true)) {
    input.value = lookup.value
    return
  }
  lookup.value = value
  manualHours.value = 48
  manualProfile.value = undefined
  manualMessage.value = ''
}
watch(manualProfile, person => {
  if (person === null) { manualMessage.value = ''; manualHours.value = 48 }
})
function reloadPage() {
  if (!confirmDiscard('새로고침할까요?')) return
  manualMessage.value = ''
  manualHours.value = 48
  reload()
}
const job = computed(() => result.value?.job)
const failures: Record<string, string> = {
  AI_SERVICE_NOT_CONFIGURED: '추천 AI에 연결할 수 없어요.',
  MODEL_NOT_CONFIGURED: '추천 AI에 연결할 수 없어요.',
  MODEL_UNAVAILABLE: '추천 AI에 연결할 수 없어요.',
  MODEL_TIMEOUT: '추천 응답 시간이 지났어요.',
  OUTPUT_INVALID: '추천 결과를 확인하지 못했어요.',
}
const failureMessage = computed(() => failures[job.value?.error?.code ?? ''] ?? '추천을 완료하지 못했어요.')
// Generated drafts can have several different requirements with the same heading.
function itemTitle(itemId: string) {
  const all = posting.value?.items ?? []
  const item = all.find(row => row.itemId === itemId)
  if (!item) return '이전 공고 항목'
  const title = item.title.trim()
  const generic = !title || title === '의뢰 범위' || all.some(r => r.itemId !== itemId && r.title.trim() === title)
  return generic && item.text?.trim() ? item.text.trim() : title || '제목 없는 항목'
}
function filterName(itemId: string) {
  const label = itemTitle(itemId)
  const same = (posting.value?.items ?? []).filter(other => itemTitle(other.itemId) === label)
  return label + (same.length > 1 ? ' (' + (same.findIndex(x => x.itemId === itemId) + 1) + ')' : '')
}

const query = ref('')
const selectedItem = ref('')
useCandidateReturn(id, result, query, selectedItem)
// Keep the server-provided quotation intact, separating only its display label.
function citation(reason: string) {
  const match = /^(.+?)\s*·\s*«([\s\S]+)»$/.exec(reason)
  return match ? { label: match[1], quote: match[2] } : { label: '', quote: reason }
}
const showResults = computed(() => !pending.value && job.value?.status === 'SUCCEEDED' && !!result.value?.developers.length)
const filterItems = computed(() => posting.value?.items.filter(item => item.state === 'KNOWN' && !!item.itemId) ?? [])
const matches = computed(() => {
  const term = query.value.trim().toLowerCase()
  return (result.value?.developers ?? []).filter(row =>
    (!selectedItem.value || row.matchedItemIds.includes(selectedItem.value)) &&
    (!term || [row.nickname, row.headline, ...row.skills, ...row.experienceTitles, ...row.reasons]
      .some(value => value?.toLowerCase().includes(term))))
})
function resetFilters() { query.value = ''; selectedItem.value = '' }
watch(() => result.value?.developers, rows => {
  if (recipient.value && (!rows?.some(row => row.memberId === recipient.value) || hasSent(recipient.value))) message.value = recipient.value = ''
})
watch(() => job.value?.aiRunId, () => { resetFilters(); recipient.value = ''; message.value = '' })

function openRequest(id: string) {
  if (candidateDraft.value && !confirmDiscard('다른 개발자에게 작성할까요?')) return
  recipient.value = id
  candidateHours.value = 48
  message.value = ''
  nextTick(() => document.getElementById('invite-' + id)?.focus())
}
function closeRequest(member: string) {
  if (candidateDraft.value && !window.confirm('작성 중인 지원 요청을 지울까요?')) return
  message.value = recipient.value = ''
  nextTick(() => document.getElementById('request-' + member)?.focus())
}
</script>

<template>
  <div class="rec-page">
    <RouterLink :to="{ name: 'postings' }" class="rec-back"><ArrowLeft :size="16" aria-hidden="true" />내 공고</RouterLink>
    <header class="page-head">
      <div><h1>공고별 개발자 추천</h1><p class="muted">비슷한 작업을 해 본 개발자를 찾고, 의뢰 전에 확인할 내용을 살펴보세요.</p></div>
      <button v-if="posting || error" type="button" aria-label="새로고침" title="새로고침" :disabled="busy" @click="reloadPage"><RefreshCw :size="18" aria-hidden="true"/><span>새로고침</span></button>
    </header>
    <p v-if="error" class="error" role="alert">{{ error }}</p>
    <p v-if="notice" class="message" role="status">{{ notice }}</p>
    <p v-if="busy && !posting" role="status">공고를 불러오는 중…</p>

    <template v-if="posting && result">
      <section class="rec-brief">
        <span class="rec-icon"><Sparkles :size="20" aria-hidden="true"/></span>
        <div><h2>{{ posting.title }}</h2><p>{{ posting.brief }}</p></div>
        <RouterLink :to="{ name: 'support-requests', query: { box: 'sent', posting: id } }">이 공고에 보낸 지원 요청 <ArrowRight :size="16" aria-hidden="true"/></RouterLink>
        <RouterLink :to="{ name: 'posting-applicants', params: { id } }">이 공고의 지원자 확인 <ArrowRight :size="16" aria-hidden="true"/></RouterLink>
      </section>

      <p v-if="checking" class="muted" role="status">공개 범위와 추천 내역을 확인하고 있어요.</p>
      <section v-else-if="showResults" :data-recommend-run="job?.aiRunId" class="rec-results" aria-labelledby="results-title">
        <div class="result-summary">
          <div>
            <h2 id="results-title">추천 후보 {{ result.developers.length }}명</h2>
            <p class="muted">추천 대상 {{ result.eligibleCandidateCount }}명 중 {{ result.consideredCandidateCount }}명의 작업 경험을 공고와 비교했어요.</p>
          </div>
          <label class="rec-search"><Search :size="18" aria-hidden="true"/><input v-model="query" type="search" aria-label="추천 후보 검색" placeholder="이름, 기술, 경험 검색"></label>
        </div>
        <div v-if="filterItems.length > 1" class="item-filters" aria-label="연관 항목 필터" role="group">
          <button type="button" :aria-pressed="!selectedItem" @click="selectedItem = ''">모두</button>
          <button v-for="item in filterItems" :key="item.itemId" type="button" :aria-pressed="selectedItem === item.itemId" :title="itemTitle(item.itemId)" @click="selectedItem = item.itemId">{{ filterName(item.itemId) }}</button>
          <span class="muted" role="status">{{ matches.length }}명 표시</span>
        </div>
        <p v-if="!matches.length" role="status" class="panel">현재 검색 조건에 맞는 후보가 없어요. <button @click="resetFilters">검색 초기화</button></p>
        <div class="candidate-gallery" :class="{ single: matches.length === 1 }">
          <article v-for="candidate in matches" :key="candidate.memberId" class="candidate">
            <header>
              <PersonMark :name="candidate.nickname" :size="48" />
              <div><h3>{{ candidate.nickname }}</h3><p v-if="candidate.headline">{{ candidate.headline }}</p></div>
            </header>
            <div v-if="candidate.reasons.length" class="evidence">
              <h4><CircleCheck :size="16" aria-hidden="true"/>추천 근거</h4>
              <div v-for="(reason, index) in candidate.reasons" :key="index" class="citation" :class="{ question: reason.startsWith('확인 필요') }">
                <span v-if="citation(reason).label">{{ citation(reason).label }}</span>
                <p>{{ citation(reason).quote }}</p>
              </div>
            </div>
            <p v-if="candidate.matchedItemIds.length" class="match-line"><strong>연관 항목</strong>{{ candidate.matchedItemIds.map(itemTitle).join(', ') }}</p>
            <div v-if="candidate.unverifiedItemIds.length" class="verify">
              <CircleHelp :size="16" aria-hidden="true"/><span><strong>추가 확인 항목</strong>{{ candidate.unverifiedItemIds.map(itemTitle).join(', ') }}</span>
            </div>
            <ul v-if="candidate.skills.length" class="gallery-tags" aria-label="보유 기술">
              <li v-for="skill in candidate.skills" :key="skill" class="badge">{{ skill }}</li>
            </ul>
            <details v-if="candidate.experienceTitles.length" :id="'projects-' + candidate.memberId" class="portfolios">
              <summary>등록한 프로젝트 {{ candidate.experienceTitles.length }}건</summary>
              <ul><li v-for="(title, i) in candidate.experienceTitles" :key="i">{{ title }}</li></ul>
            </details>
            <form v-if="canManage && recipient === candidate.memberId && !hasSent(candidate.memberId)"
              class="fields" @submit.prevent="invite(candidate.memberId, message.trim(), candidateHours)">
              <p><strong>{{ candidate.nickname }}</strong>님에게 이 공고를 보냅니다. 지원서는 개발자가 직접 제출해야 해요.</p>
              <label>지원 요청 메시지<textarea :id="'invite-' + candidate.memberId" v-model="message" rows="3" maxlength="4000" required :disabled="busy" @keydown.esc="closeRequest(candidate.memberId)" /></label>
              <ResponseHours v-model="candidateHours" :disabled="busy" :deadline="posting.recruitDeadline" />
              <div class="actions"><button class="primary" :disabled="busy || !message.trim()">지원 요청 보내기</button><button type="button" :disabled="busy" @click="closeRequest(candidate.memberId)">닫기</button></div>
            </form>
            <footer>
              <RouterLink :id="'portfolio-' + candidate.memberId" class="button-link" :to="{ name: 'developer-portfolio', params: { memberId: candidate.memberId }, query: { posting: id } }">프로필·프로젝트</RouterLink>
              <RouterLink v-if="candidate.application" class="button-link"
                :to="{ name: 'posting-applicants', params: { id }, query: { application: candidate.application.applicationId } }">
                {{ applicationLabels[candidate.application.status] ?? '지원서 보기' }}
              </RouterLink>
              <RouterLink v-else-if="candidate.supportRequest" class="button-link"
                :to="{ name: 'support-requests', query: { box: 'sent', posting: id, request: candidate.supportRequest.invitationId } }">
                <span v-if="candidate.supportRequest.status === 'PENDING'" role="status">요청 보냄</span>
                {{ candidate.supportRequest.status === 'PENDING' ? ' · ' : '' }}{{ supportRequestLabels[candidate.supportRequest.status] ?? '지원 요청 보기' }}
              </RouterLink>
              <span v-else-if="hasSent(candidate.memberId)" class="badge" role="status">요청 보냄</span>
              <button v-if="!hasSent(candidate.memberId) && canManage && recipient !== candidate.memberId" :id="'request-' + candidate.memberId" class="primary" type="button" :disabled="busy" @click="openRequest(candidate.memberId)">{{ candidate.supportRequest ? '다시 지원 요청' : '지원 요청' }}<ArrowRight :size="16" aria-hidden="true" /></button>
            </footer>
          </article>
        </div>
        <p v-if="matches.length" class="muted scope-note">‘연관 항목’은 개발자의 경험과 일부라도 겹치는 요구사항이에요. ‘추가 확인 항목’은 개발자에게 직접 물어보세요. 세부 조건과 비용, 일정은 제출된 제안서에서 확인하세요. 지원 요청만으로 지원이나 선정이 확정되지 않아요.</p>
      </section>

    <p v-if="pending" class="panel" role="status">AI가 이 공고의 요구 항목에 맞는 개발자를 찾고 있어요.</p>
    <template v-else>
      <p v-if="job?.status === 'FAILED'" class="error" role="status">{{ failureMessage }} 공고의 지원자와 공개 프로필은 계속 확인할 수 있어요.</p>
      <p v-else-if="job?.status === 'STALE'" class="message">공고나 후보 정보가 바뀌었어요. 최신 기준으로 추천을 다시 실행해 주세요.</p>
      <p v-else-if="!checking && job?.status === 'SUCCEEDED' && !result.developers.length" class="panel" role="status">
        <template v-if="!result.eligibleCandidateCount">지금 이 공고에 추천할 수 있는 개발자가 없어요.</template>
        <template v-else-if="!result.consideredCandidateCount">공고와 비교할 수 있는 작업 경험을 찾지 못했어요.</template>
        <template v-else>현재 공개된 작업 경험에서 공고와 일치하는 근거를 찾지 못했어요.</template>
        아래에서 개발자 ID로 공개 프로필을 직접 조회할 수 있어요.
      </p>
      <p v-if="!canManage" class="muted">모집 중인 공고에서 추천과 지원 요청을 진행할 수 있어요.</p>
      <section v-else-if="policy" class="panel fields">
        <h2>{{ job ? '추천 다시 실행' : 'AI 추천 받기' }}</h2>
        <p>AI가 공고의 요구 항목과 추천에 동의한 개발자의 프로필을 바탕으로 후보를 제안해요.</p>
        <details><summary>추천 데이터 이용 안내</summary><p>{{ policy.content }}</p></details>
        <label class="check"><input v-model="consent" type="checkbox">개발자 추천을 위한 데이터 이용에 동의합니다.</label>
        <div class="actions">
          <button type="button" class="primary" :disabled="!consent || busy || checking" @click="(!candidateDraft || confirmDiscard('추천을 다시 실행할까요?')) && start()">AI 추천 실행</button>
          <button v-if="job?.status === 'SUCCEEDED'" type="button" :disabled="busy" @click="(!candidateDraft || confirmDiscard('추천 동의를 철회할까요?')) && revoke()">이 추천 동의 철회</button>
        </div>
      </section>
    </template>

    <form class="panel lookup" @submit.prevent="findDeveloper(lookup)">
      <label>개발자 ID로 찾기<input :value="lookup" @input="editLookup" :disabled="busy" inputmode="numeric" pattern="[1-9][0-9]{0,18}" required /></label>
      <div class="lookup-action"><button type="submit" :disabled="busy">공개 프로필 조회</button></div>
    </form>

    <p v-if="manualProfile === null" role="status">조회할 수 있는 공개 프로필을 찾지 못했어요.</p>
    <article v-else-if="manualProfile" class="panel fields" aria-label="공개 개발자 프로필">
      <h2>개발자 #{{ manualProfile.memberId }}</h2>
      <p v-if="manualProfile.headline">{{ manualProfile.headline }}</p>
      <ul v-if="manualProfile.experiences.length">
        <li v-for="experience in manualProfile.experiences" :key="experience.experienceId">{{ experience.title }}</li>
      </ul>
      <RouterLink :to="{ name: 'developer-portfolio', params: { memberId: manualProfile.memberId }, query: { posting: id, source: 'lookup' } }">프로필·프로젝트</RouterLink>
      <form v-if="canManage && manualProfile.availableForNewWork && !hasSent(manualProfile.memberId)"
        class="fields" @submit.prevent="invite(manualProfile.memberId, manualMessage.trim(), manualHours, true)">
        <p>위 개발자에게 공고를 보냅니다. 실제 지원은 개발자가 결정해요.</p>
        <label>직접 지원 요청 메시지<textarea ref="manualField" v-model="manualMessage" rows="3" maxlength="4000" required /></label>
        <ResponseHours v-model="manualHours" :disabled="busy" :deadline="posting.recruitDeadline" />
        <div><button :disabled="busy || !manualMessage.trim()">직접 지원 요청 보내기</button></div>
      </form>
    </article>

    </template>
  </div>
</template>

<style scoped>
.rec-brief p, .candidate h3, .item-filters button { overflow-wrap:anywhere; min-width:0; }
.candidate .evidence p { white-space:pre-line; overflow-wrap:anywhere; }
.rec-page button:focus-visible, .rec-page a:focus-visible { outline:3px solid #2456d8; outline-offset:3px; }
.rec-back, .rec-brief a, .candidate h4, .rec-search, .verify { display:flex; align-items:center; gap:7px; }
.rec-back { width:fit-content; color:var(--muted); margin-bottom:13px; font-size:14px; }
.rec-back:hover { color:var(--blue); }
.rec-brief { display:flex; flex-wrap:wrap; align-items:center; gap:14px; border:1px solid #d8e4ff; border-radius:11px; padding:15px 18px; background:#eff4ff; margin-bottom:24px; }
.rec-brief h2 { font-size:17px; margin-bottom:3px; }
.rec-brief p, .candidate header p { color:var(--muted); font-size:14px; }
.rec-brief a { margin-left:auto; color:var(--blue-dark); font-weight:650; font-size:14px; flex-shrink:0; }
.rec-icon { display:grid; place-items:center; flex-shrink:0; color:var(--blue); width:40px; height:40px; border-radius:10px; background:#dfe9ff; }
.result-summary, .candidate header, .candidate footer, .item-filters { display:flex; align-items:center; gap:12px; }
.result-summary { justify-content:space-between; flex-wrap:wrap; margin-bottom:16px; }
.result-summary h2 { margin-bottom:3px; font-size:21px; }
.rec-page .rec-search { position:relative; flex-direction:row; min-width: min(265px,100%); }
.rec-search svg { position:absolute; left:13px; color:var(--muted); }
.rec-search input { padding:10px 12px 10px 39px; font-weight:450; }
.item-filters { flex-wrap:wrap; margin-bottom:14px; gap:7px; }
.item-filters button { padding:6px 12px; font-size:14px; min-height:35px; max-width:100%; height:auto; white-space:normal; text-align:left; word-break:keep-all; }
.item-filters button[aria-pressed=true] { background:#eaf0ff; border-color:#9cb9ff; color:var(--blue-dark); }
.item-filters span { margin-left:auto; }
.candidate-gallery { display:grid; grid-template-columns: repeat(2,minmax(0,1fr)); gap:16px; align-items:stretch; }
.candidate { display:flex; flex-direction:column; gap:13px; border:1px solid var(--line); border-radius:13px; background:white; padding:21px 22px 16px; }
.candidate h3 { font-size:20px; margin-bottom:3px; }
.candidate .badge { background:#f1f4f9; color:#38506e; font-size:13px; font-weight:550; }
.match-line { display:flex; gap:10px; font-size:14px; color:var(--reading); }
.candidate :where(.portfolios,.match-line) strong { flex:none; color:var(--ink); }
.candidate .evidence { border-left:3px solid #84a3f6; border-radius:5px 9px 9px 5px; padding:12px 14px; background:#f0f5ff; color:#203c68; }
.evidence h4 { font-size:14px; margin:0 0 5px; color:var(--blue-dark); }
.citation + .citation { margin-top:10px; }
.citation span { color:#39537b; font-size:14px; }
.citation p { margin-top:3px; font-size:16px; line-height:1.65; word-break:keep-all; }
.candidate .portfolios summary { cursor:pointer; color:var(--reading); font-size:14px; font-weight:600; }
.candidate .portfolios ul { margin:4px 0 0; padding-left:1.25rem; }
.candidate .portfolios li { overflow-wrap:anywhere; }
.candidate .fields { display:grid; gap:12px; border-top:1px solid var(--line); padding-top:14px; }
.candidate .gallery-tags .badge { font-size:14px; overflow-wrap:anywhere; max-width:100%; white-space:normal; }
.candidate-gallery.single { grid-template-columns:minmax(0,1fr); }
.candidate-gallery.single .candidate { gap:12px; }
@media (min-width:960px) {
  .candidate-gallery.single .candidate {
    display:grid; grid-template-columns:minmax(0,1fr) minmax(0,1.75fr); gap:12px 28px; align-items:start;
  }
  .single .candidate > header { grid-area:1/1; }
  .single .candidate > .gallery-tags { grid-area:2/1; }
  .single .candidate > .portfolios { grid-area:3/1; }
  .single .candidate > .evidence { grid-area:1/2; }
  .single .candidate > .match-line { grid-area:2/2; }
  .single .candidate > .verify { grid-area:3/2; }
  .single .candidate > .fields, .single .candidate > footer { grid-column:1/-1; }
}
.rec-page .lookup .lookup-action { align-self:end; }
.item-filters button[aria-pressed=true] { font-weight:700; box-shadow:inset 0 -2px var(--blue); }
.rec-brief > div, .candidate > header > div { min-width:0; overflow-wrap:anywhere; }
.candidate .match-line, .verify { overflow-wrap:anywhere; font-size:15px; }
.candidate .verify svg { flex:none; }
.candidate .match-line { flex-wrap:wrap; gap:3px 10px; }
.rec-page .rec-search { min-width:0; width:min(300px,100%); }
.rec-page .rec-search input { width:100%; padding-left:40px; }
.evidence .question { color:#7c4812; }
.verify { color:#854608; align-items:flex-start; }
.verify svg { margin-top:3px; }
.verify strong { margin-right:9px; }
.candidate footer { margin-top:auto; border-top:1px solid var(--border); padding-top:14px; justify-content:flex-end; flex-wrap:wrap; gap:8px; }
.scope-note { margin:14px 0 26px; }
.rec-page .lookup { display:flex; align-items:flex-end; gap:12px; flex-wrap: wrap; }
.rec-page .lookup label { flex:1 1 200px; }
@media (max-width: 760px) {
  .rec-page .page-head { display:grid; grid-template-columns:1fr auto; align-items:center; gap:8px; }
  .rec-page .page-head > div { display:contents; }
  .rec-page .page-head .muted { grid-area:2/1/3/-1; margin:0; font-size:14px; }
  .rec-page .page-head button { padding:8px; font-size:14px; min-height:44px; }
  .candidate-gallery { grid-template-columns:1fr; }
  .candidate { padding:17px 16px; }
  .rec-brief { display:grid; grid-template-columns:auto 1fr; align-items:start; padding:14px; gap:10px; }
  .rec-brief a { grid-column:2; margin:0; }
  .rec-icon { width:30px; height:30px; }
  .rec-page .rec-search { width:100%; }
  .candidate .portfolios summary, .item-filters button, .rec-back, .rec-brief a { min-height:44px; }
  .candidate .portfolios summary { padding-block:10px; }
  .candidate footer :is(button,a) { padding:8px 12px; font-size:14px; min-height:44px; }
  .candidate .evidence { padding:12px; }
  .rec-brief { grid-template-columns:auto minmax(0,1fr); }
  .rec-page .page-head { grid-template-columns:minmax(0,1fr) auto; }
  .rec-page .page-head h1 { word-break:keep-all; overflow-wrap:anywhere; }
}
@media(max-width:430px) {
  .rec-page .page-head .muted { display:none; }
  .rec-page .page-head button { width:44px; min-width:44px; }
  .rec-page .page-head button span { display:none; }
  .rec-back { margin-bottom:6px; }
  .rec-brief { margin-bottom:16px; padding-block:12px 6px; row-gap:4px; }
}
@media(max-width:380px) {
  .candidate footer :is(button,a) { width:100%; }
  .rec-brief .rec-icon { display:none; }
  .rec-brief { grid-template-columns:minmax(0,1fr); }
  .rec-brief a { grid-column:1; }
  .rec-page .page-head h1 { font-size:23px; }
}
</style>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { ArrowLeft, ArrowRight, CircleCheck, CircleHelp, RefreshCw, Search, Sparkles } from 'lucide-vue-next'
import { useRecommendations } from './useRecommendations'

const id = String(useRoute().params.id)
const { posting, result, policy, consent, canManage, busy, pending, error, notice, hasSent, reload, start, revoke, manualProfile, findDeveloper, invite } = useRecommendations(id)
const recipient = ref('')
const message = ref('')
const lookup = ref('')
const manualMessage = ref('')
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
  if (!item) return '요구 항목 #' + itemId
  const title = item.title.trim()
  const generic = !title || title === '의뢰 범위' || all.some(r => r.itemId !== itemId && r.title.trim() === title)
  return generic && item.text?.trim() ? item.text.trim() : title || '요구 항목 #' + itemId
}
function filterName(itemId: string) {
  const label = Array.from(itemTitle(itemId))
  if (label.length <= 32) return label.join('')
  const prefix = label.slice(0, 30).join('')
  const all = posting.value?.items ?? []
  const same = all.filter(other => itemTitle(other.itemId).startsWith(prefix))
  return prefix + '…' + (same.length > 1 ? ' (' + (same.findIndex(x => x.itemId === itemId) + 1) + ')' : '')
}

const query = ref('')
const selectedItem = ref('')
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
watch(() => job.value?.aiRunId, () => { resetFilters(); recipient.value = ''; message.value = '' })

function openRequest(id: string) {
  recipient.value = id
  message.value = ''
}
</script>

<template>
  <div class="rec-page">
    <RouterLink :to="{ name: 'postings' }" class="rec-back"><ArrowLeft :size="15" aria-hidden="true" />내 공고</RouterLink>
    <header class="page-head">
      <div><h1>공고별 개발자 추천</h1><p class="muted">비슷한 작업을 해 본 개발자를 찾고, 의뢰 전에 확인할 내용을 살펴보세요.</p></div>
      <button v-if="posting || error" type="button" :disabled="busy" @click="reload"><RefreshCw :size="15" aria-hidden="true"/>새로고침</button>
    </header>
    <p v-if="error" class="error" role="alert">{{ error }}</p>
    <p v-if="notice" class="message" role="status">{{ notice }}</p>
    <p v-if="busy && !posting" role="status">공고를 불러오는 중…</p>

    <template v-if="posting && result">
      <section class="rec-brief">
        <span class="rec-icon"><Sparkles :size="20" aria-hidden="true"/></span>
        <div><h2>{{ posting.title }}</h2><p>{{ posting.brief }}</p></div>
        <RouterLink :to="{ name: 'posting-applicants', params: { id } }">이 공고의 지원자 확인 <ArrowRight :size="15" aria-hidden="true"/></RouterLink>
      </section>

      <section v-if="showResults" :data-recommend-run="job?.aiRunId" class="rec-results" aria-labelledby="results-title">
        <div class="result-summary">
          <div>
            <h2 id="results-title">추천 후보 {{ result.developers.length }}명</h2>
            <p class="muted">추천 대상 {{ result.eligibleCandidateCount }}명 중 {{ result.consideredCandidateCount }}명을 분석 후보로 골랐어요. AI는 선별한 경험 원문을 검토했어요.</p>
          </div>
          <label class="rec-search"><Search :size="17" aria-hidden="true"/><input v-model="query" type="search" aria-label="추천 후보 검색" placeholder="이름, 기술, 경험 검색"></label>
        </div>
        <div v-if="filterItems.length > 1" class="item-filters" aria-label="연관 항목 필터" role="group">
          <button type="button" :aria-pressed="!selectedItem" @click="selectedItem = ''">모두</button>
          <button v-for="item in filterItems" :key="item.itemId" type="button" :aria-pressed="selectedItem === item.itemId" :title="itemTitle(item.itemId)" @click="selectedItem = item.itemId">{{ filterName(item.itemId) }}</button>
          <span class="muted" role="status">{{ matches.length }}명 표시</span>
        </div>
        <p v-if="!matches.length" role="status" class="panel">현재 검색 조건에 맞는 후보가 없어요. <button @click="resetFilters">검색 초기화</button></p>
        <div class="candidate-gallery">
          <article v-for="candidate in matches" :key="candidate.memberId" class="candidate">
            <header>
              <span class="initial" aria-hidden="true">{{ Array.from(candidate.nickname || '')[0] || '·' }}</span>
              <div><h3>{{ candidate.nickname }}</h3><p v-if="candidate.headline">{{ candidate.headline }}</p></div>
            </header>
            <ul v-if="candidate.skills.length" class="gallery-tags" aria-label="보유 기술">
              <li v-for="skill in candidate.skills" :key="skill" class="badge">{{ skill }}</li>
            </ul>
            <div v-if="candidate.experienceTitles.length" class="portfolios">
              <strong>관련 경험</strong><span>{{ candidate.experienceTitles.join(' · ') }}</span>
            </div>
            <div v-if="candidate.reasons.length" class="evidence">
              <h4><CircleCheck :size="16" aria-hidden="true"/>추천 근거</h4>
              <p v-for="(reason, index) in candidate.reasons" :key="index" :class="{ question: reason.startsWith('확인 필요') }">{{ reason }}</p>
            </div>
            <p v-if="candidate.matchedItemIds.length" class="match-line"><strong>연관 항목</strong>{{ candidate.matchedItemIds.map(itemTitle).join(', ') }}</p>
            <div v-if="candidate.unverifiedItemIds.length" class="verify">
              <CircleHelp :size="16" aria-hidden="true"/><span><strong>추가 확인 항목</strong>{{ candidate.reasons.some(reason => reason.startsWith('확인 필요')) ? '위 질문으로 아직 확인되지 않은 범위를 물어보세요.' : candidate.unverifiedItemIds.map(itemTitle).join(', ') }}</span>
            </div>
            <form v-if="canManage && recipient === candidate.memberId && !hasSent(candidate.memberId)"
              class="fields" @submit.prevent="invite(candidate.memberId, message.trim())">
              <label>지원 요청 메시지<textarea v-model="message" rows="3" maxlength="4000" required /></label>
              <div class="actions"><button class="primary" :disabled="busy || !message.trim()">지원 요청 보내기</button><button type="button" :disabled="busy" @click="recipient = ''">닫기</button></div>
            </form>
            <footer>
              <RouterLink class="button-link" :to="{ name: 'developer-portfolio', params: { memberId: candidate.memberId }, query: { posting: id } }">프로필·프로젝트</RouterLink>
              <span v-if="hasSent(candidate.memberId)" class="badge" role="status">요청 보냄</span>
              <button v-else-if="canManage && recipient !== candidate.memberId" class="primary" type="button" :disabled="busy" @click="openRequest(candidate.memberId)">지원 요청<ArrowRight :size="15" aria-hidden="true" /></button>
            </footer>
          </article>
        </div>
        <p class="muted scope-note">연관 항목은 일부 작업만 해당할 수 있어요. 필요한 기능과 담당 범위는 지원 전에 개발자에게 확인하세요.</p>
      </section>

    <p v-if="pending" class="panel" role="status">AI가 이 공고의 요구 항목에 맞는 개발자를 찾고 있어요.</p>
    <template v-else>
      <p v-if="job?.status === 'FAILED'" class="error" role="status">{{ failureMessage }} 공고의 지원자와 공개 프로필은 계속 확인할 수 있어요.</p>
      <p v-else-if="job?.status === 'STALE'" class="message">공고나 후보 정보가 바뀌었어요. 최신 기준으로 추천을 다시 실행해 주세요.</p>
      <p v-else-if="job?.status === 'SUCCEEDED' && !result.developers.length" class="panel">추천 대상 {{ result.eligibleCandidateCount }}명 중 {{ result.consideredCandidateCount }}명을 추천 분석 후보로 골랐어요.
        검토한 경험에서 공고와 일치하는 근거를 찾지 못했어요. 아래에서 개발자 ID로 공개 프로필을 직접 조회할 수 있어요.</p>
      <p v-if="!canManage" class="muted">모집 중인 공고에서 추천과 지원 요청을 진행할 수 있어요.</p>
      <section v-else-if="policy" class="panel fields">
        <h2>{{ job ? '추천 다시 실행' : 'AI 추천 받기' }}</h2>
        <p>AI가 공고의 요구 항목과 추천에 동의한 개발자의 프로필을 바탕으로 후보를 제안해요.</p>
        <details><summary>추천 데이터 이용 안내</summary><p>{{ policy.content }}</p></details>
        <label class="check"><input v-model="consent" type="checkbox">개발자 추천을 위한 데이터 이용에 동의합니다.</label>
        <div class="actions">
          <button type="button" class="primary" :disabled="!consent || busy" @click="start">AI 추천 실행</button>
          <button v-if="job?.status === 'SUCCEEDED'" type="button" :disabled="busy" @click="revoke">이 추천 동의 철회</button>
        </div>
      </section>
    </template>

    <form class="panel lookup" @submit.prevent="manualMessage = ''; findDeveloper(lookup)">
      <label>개발자 ID로 찾기<input v-model.trim="lookup" inputmode="numeric" pattern="[1-9][0-9]{0,18}" required /></label>
      <div><button type="submit">공개 프로필 조회</button></div>
    </form>

    <p v-if="manualProfile === null" role="status">조회할 수 있는 공개 프로필을 찾지 못했어요.</p>
    <article v-else-if="manualProfile" class="panel fields" aria-label="공개 개발자 프로필">
      <h2>{{ manualProfile.headline || '공개 개발자 프로필' }}</h2>
      <ul v-if="manualProfile.experiences.length">
        <li v-for="experience in manualProfile.experiences" :key="experience.experienceId">{{ experience.title }}</li>
      </ul>
      <RouterLink :to="{ name: 'developer-portfolio', params: { memberId: manualProfile.memberId }, query: { posting: id } }">프로필·프로젝트</RouterLink>
      <form v-if="canManage && manualProfile.availableForNewWork && !hasSent(manualProfile.memberId)"
        class="fields" @submit.prevent="invite(manualProfile.memberId, manualMessage.trim(), true)">
        <label>직접 지원 요청 메시지<textarea v-model="manualMessage" rows="3" maxlength="4000" required /></label>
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
.rec-brief { display:flex; align-items:center; gap:14px; border:1px solid #d8e4ff; border-radius:11px; padding:15px 18px; background:#eff4ff; margin-bottom:24px; }
.rec-brief h2 { font-size:17px; margin-bottom:3px; }
.rec-brief p, .candidate header p { color:var(--muted); font-size:14px; }
.rec-brief a { margin-left:auto; color:var(--blue-dark); font-weight:650; font-size:14px; flex-shrink:0; }
.rec-icon, .initial { display:grid; place-items:center; flex-shrink:0; color:var(--blue); width:40px; height:40px; border-radius:10px; background:#dfe9ff; }
.result-summary, .candidate header, .candidate footer, .item-filters { display:flex; align-items:center; gap:12px; }
.result-summary { justify-content:space-between; flex-wrap:wrap; margin-bottom:16px; }
.result-summary h2 { margin-bottom:3px; font-size:21px; }
.rec-page .rec-search { position:relative; flex-direction:row; min-width: min(265px,100%); }
.rec-search svg { position:absolute; left:13px; color:var(--muted); }
.rec-search input { padding:10px 12px 10px 39px; font-weight:450; }
.item-filters { flex-wrap:wrap; margin-bottom:14px; gap:7px; }
.item-filters button { padding:6px 12px; font-size:14px; min-height:35px; }
.item-filters button[aria-pressed=true] { background:#eaf0ff; border-color:#9cb9ff; color:var(--blue-dark); }
.item-filters span { margin-left:auto; }
.candidate-gallery { display:grid; grid-template-columns: repeat(2,minmax(0,1fr)); gap:16px; align-items:stretch; }
.candidate { display:flex; flex-direction:column; gap:13px; border:1px solid var(--line); border-radius:13px; background:white; padding:21px 22px 16px; }
.candidate h3 { font-size:20px; margin-bottom:3px; }
.initial { width:46px; height:46px; border-radius:50%; color:#1847aa; background:#e3edff; font-weight:730; font-size:19px; }
.candidate:nth-child(3n+2) .initial { background:#e0f3ef; color:#216958; }
.candidate:nth-child(3n) .initial { background:#f3ebfd; color:#754392; }
.candidate .badge { background:#f1f4f9; color:#38506e; font-size:13px; font-weight:550; }
.candidate .portfolios, .match-line { display:flex; gap:10px; font-size:14px; color:var(--reading); }
.candidate :where(.portfolios,.match-line) strong { flex:none; color:var(--ink); }
.candidate .evidence { border-left:3px solid #84a3f6; border-radius:5px 9px 9px 5px; padding:12px 14px; background:#f0f5ff; color:#203c68; }
.evidence h4 { font-size:14px; margin:0 0 5px; color:var(--blue-dark); }
.evidence p + p { margin-top:7px; }
.evidence .question { color:#7c4812; }
.verify { color:#925105; align-items:flex-start; font-size:14px; }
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
  .rec-page .page-head button { padding:8px; font-size:13px; min-height:36px; }
  .candidate-gallery { grid-template-columns:1fr; }
  .candidate { padding:17px 16px; }
  .rec-brief { display:grid; grid-template-columns:auto 1fr; align-items:start; padding:14px; gap:10px; }
  .rec-brief a { grid-column:2; margin:0; }
  .rec-icon { width:30px; height:30px; }
  .rec-page .rec-search { width:100%; }
  .candidate footer :is(button,a) { padding:9px; font-size:13px; }
}
</style>

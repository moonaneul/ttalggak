<script setup lang="ts">
import { displayName, displayText } from "../display-label"
import { displayFit, cardRating, stackNeeds, scoreFit } from './fit'
import { profileFeedback } from '../policy-api'
import HelpTip from '../HelpTip.vue'
import ResponseHoursField from '../ResponseHoursField.vue'
import { computed, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import DataNotice from '../DataNotice.vue'
import { UserRound } from 'lucide-vue-next'
import { applicationLabels } from '../recruitment'
import { canRequestCandidate, defaultResponseHours, supportRequestLabels, validResponseHours, type Candidate } from './matching-api'
import { visibleCandidates } from './evidence'
import { useRecommendations } from './useRecommendations'

const id = String(useRoute().params.id)
const { posting, result, policy, consent, canManage, busy, pending, error, notice, reload, start, invite } = useRecommendations(id)
const rerollDialog = ref<HTMLDialogElement>()
const recipient = ref('')
const message = ref('')
const responseHours = ref<number | null>(defaultResponseHours)
const job = computed(() => result.value?.job)
const candidates = computed(() => visibleCandidates(result.value))
const tasks = computed(() => posting.value?.items.filter(i => i.state === 'KNOWN') ?? [])
const stack = computed(() => stackNeeds(posting.value))
const demoRatings = import.meta.env.VITE_DEMO_RATINGS === 'true' ||
  (import.meta.env.DEV && ['localhost', '127.0.0.1', '[::1]'].includes(location.hostname))
const ratings = ref<Record<string, ReturnType<typeof cardRating>>>({})
watch(() => [job.value?.aiRunId, ...candidates.value.map(c => c.memberId)].join(','), async (_, __, cleanup) => {
  let current = true
  cleanup(() => { current = false })
  ratings.value = {}
  // Apply all ratings together so the cards don't move after each individual response.
  const entries = await Promise.all(candidates.value.map(async ({memberId}) => {
    try {
      return [memberId, cardRating(await profileFeedback(memberId), demoRatings)] as const
    } catch {
      return [memberId, {value:null, label:'평점을 불러오지 못했어요'}] as const
    }
  }))
  if (current) ratings.value = Object.fromEntries(entries)
}, { immediate: true })

function sharedActivity(task: string, quote: string, candidate: Candidate) {
  const source = candidate.citedExperiences?.find(exp => exp.descriptions.some(line => line.includes(quote)))
  const project = source ? '‘' + displayText(source.title) + '’에서 ' : ''
  const view = task.match(/([가-힣]{2,8})\s*(?:정보|현황|내역|상태|목록|결과)(?:을|를|이|가)?\s*(?:바로\s*)?(?:확인|조회|표시|보여|볼 수)/)
  if (view && /표시했|표시하고|보여주|조회할|보여 줬/.test(quote)) {
    const subject = view[1]
    if (quote.includes(subject)) return project + subject + ' 정보를 화면에 보여준 경험이 있어요. 이번 의뢰에서도 ' + subject + ' 내역을 확인하는 데 이 경험이 도움이 될 수 있어요.'
    if (source?.title.includes(subject) && /목록.{0,6}상세.{0,6}연결/.test(quote))
      return project + '목록과 상세 화면을 연결한 경험이 있어요. 이번 의뢰와는 ' + subject + ' 내역을 한눈에 볼 수 있게 하는 점이 비슷해요.'
  }
  return ''
}

function evidence(candidate: Candidate) {
  const matched = tasks.value.filter(i => candidate.matchedItemIds.includes(i.itemId)
    && !candidate.unverifiedItemIds.includes(i.itemId))
  const similar = new Set<typeof tasks.value[number]>()
  let connection = ''
  const quotes = new Set<string>()
  const notes = new Set<string>()
  for (const reason of candidate.reasons) {
    if (reason.startsWith('확인 필요 · ')) {
      const gap = reason.match(/관련 경험에서 ‘(.+)’ 조건도 구현했는지/)
      if (gap) notes.add('‘' + gap[1] + '’까지 구현했는지는 경력에 나와 있지 않아요.')
      continue
    }
    const match = reason.match(/^(.+?) · (?:관련 구현 기록|유사 구현 기록|검색된 구현 기록)[^·]* · «([\s\S]+)»$/)
    if (!match) { notes.add(reason); continue }
    quotes.add(match[2])
    // Compound items can have several quotations. Count each original task once.
    const label = match[1]
    const hits = tasks.value.filter(i => i.title === label || (label.length >= 4 && i.text.includes(label)))
    if (hits.length === 1 && candidate.unverifiedItemIds.includes(hits[0].itemId)) {
      similar.add(hits[0])
      connection ||= sharedActivity(hits[0].text, match[2], candidate)
    }
  }
  const missing = tasks.value.filter(i => !matched.includes(i) && !similar.has(i))
  const fit = scoreFit(tasks.value.length, matched.length, similar.size, stack.value, candidate.skills, ratings.value[candidate.memberId]?.value, candidate.relatedProjectCount)
  return { connection, matched, similar: [...similar], missing, ...fit, quotes: [...quotes], notes: [...notes] }
}
// Only order the final, authorized cards. Stable ties keep the service ranking.
const cards = computed(() => {
  const rows = candidates.value.map(candidate => ({ candidate, ...evidence(candidate) }))
    .sort((a,b) => (b.score ?? -1) - (a.score ?? -1))
  const scores = rows.map(row => row.score)
  return rows.map(row => ({ ...row, percent: displayFit(row.score, scores) }))
})
const sourceLabel = (candidate: Candidate) => candidate.recommendationSource === 'PROFILE'
  ? '프로필 검색'
  : candidate.matchedItemIds.length ? 'AI 추천' : '유사 경험 · 확인 필요'
watch(() => job.value?.aiRunId, () => { recipient.value = message.value = '' })
const modelUnavailable = computed(() => ['AI_SERVICE_NOT_CONFIGURED', 'MODEL_NOT_CONFIGURED', 'MODEL_UNAVAILABLE']
  .includes(job.value?.error?.code ?? ''))


function confirmReroll() {
  rerollDialog.value?.close()
  start(true)
}

function openRequest(id: string) {
  recipient.value = id
  message.value = ''
  responseHours.value = defaultResponseHours
}
async function send(candidate: Candidate) {
  if (!validResponseHours(responseHours.value)) return
  await invite(candidate, message.value.trim(), responseHours.value)
  const updated = result.value?.developers.find(row => row.memberId === candidate.memberId)
  if (updated && !canRequestCandidate(updated)) recipient.value = ''
}
</script>

<template>
  <header class="page-head">
    <h1><HelpTip label="추천 대상"><template #anchor>개발자 추천</template>프로필을 공개하고 추천에 동의한 개발자 중에서 찾아요. 이미 지원했거나 새 의뢰를 받지 않는 개발자는 제외해요.</HelpTip></h1>
    <RouterLink :to="{ name: 'postings' }" class="button-link">내 공고로 돌아가기</RouterLink>
    <button v-if="error" type="button" :disabled="busy" @click="reload">상태 다시 확인</button>
  </header>
  <p v-if="error" class="error" role="alert">{{ error }}</p>
  <p v-if="notice" class="message" role="status">{{ notice }}</p>
  <p v-if="busy && !posting" role="status">공고를 불러오는 중…</p>

  <template v-if="posting && result">
    <section class="panel">
      <h2>{{ displayText(posting.title) }}</h2>
      <div class="info-block"><strong>의뢰 내용</strong>{{ posting.brief }}</div>
      <nav class="posting-links">
        <RouterLink :to="{ name: 'posting-applicants', params: { id } }" class="button-link">지원자 확인</RouterLink>
        <RouterLink :to="{ name: 'support-requests', query: { box: 'sent', posting: id } }" class="button-link">보낸 지원 요청</RouterLink>
      </nav>
    </section>

    <p v-if="pending" class="panel" role="status">{{ job?.status === 'RUNNING' ? '개발자 분석 중…' : job?.status === 'PENDING' ? '추천 대기 중…' : '추천 상태 확인 중…' }} 공고 조건과 경험을 대조하고 있어요. 잠시 기다려 주세요.</p>
    <template v-else>
      <p v-if="job?.status === 'FAILED'" class="error" role="status">{{ candidates.length ? 'AI 연결 실패 · 키워드가 일치하는 프로필이에요.' : modelUnavailable ? 'AI에 연결할 수 없어요.' : '추천에 실패했어요. 다시 시도해 주세요.' }}</p>
      <p v-else-if="job?.status === 'STALE'" class="message">정보가 바뀌었어요. 다시 추천받아 주세요.</p>
      <p v-else-if="job?.status === 'SUCCEEDED' && result.eligibleCandidateCount > 0 && !candidates.length" class="panel" role="status">
        검토한 프로필에서 이번 작업과 연결할 만한 경험을 찾지 못했어요.
        <RouterLink class="text-link" :to="{ name: 'developer-directory' }">직접 찾기</RouterLink>
      </p>

    </template>

    <section v-if="!pending && job && candidates.length" class="recommendations" aria-label="추천 후보">
      <div class="recommendation-heading">
        <h2 aria-live="polite">검토할 개발자 {{ candidates.length }}명
          <HelpTip label="추천 기준">AI 추천은 공고와 연결된 항목을 기준으로 해요. 겹치는 키워드는 공개 기술과 경험에 나온 표현이에요.</HelpTip></h2>
        <button v-if="canManage && policy" class="primary" type="button" :disabled="busy" @click="rerollDialog?.showModal()">
          다른 후보 추천
        </button>
      </div>
      <p v-if="candidates.length === 1 && candidates[0]?.recommendationSource === 'AI'" class="notice-copy">
        이번 추천에서 관련 경험을 확인한 개발자는 한 명이에요.<template v-if="canManage && policy"> ‘다른 후보 추천’을 누르면 다시 찾아볼 수 있어요.</template>
      </p>
      <dialog v-if="canManage && policy" ref="rerollDialog" class="modal" aria-labelledby="reroll-heading">
        <div class="fields">
          <h2 id="reroll-heading">다른 후보 추천</h2>
          <p class="notice-copy">{{ policy.content.replace(/([.!?])\s+/g, '$1\n') }}</p>
          <div class="center-buttons">
            <button type="button" autofocus @click="rerollDialog?.close()">취소</button>
            <button type="button" class="primary" :disabled="busy" @click="confirmReroll">동의하고 추천받기</button>
          </div>
        </div>
      </dialog>
      <details v-if="tasks.length && cards.some(c => c.percent !== null && c.candidate.recommendationSource === 'AI')" class="fit-guide">
        <summary>적합도 높은 순 · 점수 기준 보기</summary>
        <p>기술 일치도 50점, 포트폴리오 40점, 평점 10점이에요. 평가할 수 없는 항목은 빼고 100점 만점으로 환산해요.</p>
        <p>포트폴리오는 작업 충족도 30점과 관련 프로젝트 수 10점으로 계산해요. 유사 경험은 직접 경험의 70%로 인정해요. 관련 프로젝트는 1건부터 3·5·7·9점, 5건 이상은 10점이에요.</p>
        <p v-if="demoRatings">시연 환경에서는 실제 평점이 없는 경우에만 시연 후기를 반영해요.</p>
      </details>
      <div class="gallery-grid candidate-gallery">
        <article v-for="{ candidate, connection, matched, similar, missing, percent, tech, hits, projectPoints, quotes, notes } in cards"
          :key="candidate.memberId" class="gallery-card gallery-card--developer">
          <div class="identity">
            <div class="name-row">
              <span class="avatar"><UserRound :size="20" aria-hidden="true" /></span>
              <h3 class="gallery-card-title">{{ displayName(candidate.nickname) }}</h3>
              <span class="badge">{{ sourceLabel(candidate) }}</span>
            </div>
            <div class="profile-line">
              <p v-if="candidate.headline">{{ candidate.headline }}</p>
              <strong class="rating">{{ ratings[candidate.memberId]?.label ?? '평점 확인 중…' }}</strong>
            </div>
            <ul v-if="candidate.skills.length" class="gallery-tags" aria-label="보유 기술">
              <li v-for="skill in candidate.skills" :key="skill" class="badge">{{ skill }}</li>
            </ul>
          </div>
          <div v-if="candidate.recommendationSource === 'AI' && percent !== null" class="fit">
            <div><strong>작업 적합도</strong><span>{{ percent }}%</span></div>
            <progress :value="percent" max="100" aria-label="작업 적합도" />
            <small>전체 {{ tasks.length }}개 중 직접 {{ matched.length }}개 · 유사 {{ similar.length }}개</small>
            <small v-if="projectPoints !== null">관련 프로젝트 {{ candidate.relatedProjectCount }}건 · {{ projectPoints }}/10점</small>
            <small v-else>관련 프로젝트 수를 알 수 없어 작업 충족도만으로 포트폴리오 40점을 계산했어요.</small>
            <details v-if="tech.length" class="stack-match">
              <summary>기술 {{ hits }}/{{ tech.length }} 일치 · 기준 보기</summary>
              <p v-for="group in tech" :key="group.name">
                {{ group.explicit ? '공고 기재' : group.name + ' 예상' }} · {{ group.hit || (group.options.join(' 또는 ') + ' 미확인') }}
              </p>
              <small>같은 역할의 예상 기술은 하나만 있어도 인정해요. 보유 기술은 프로필 기준이에요.</small>
            </details>
          </div>
          <div class="candidate-evidence">
            <template v-if="candidate.recommendationSource === 'AI'">
              <div>
                <strong>추천 이유</strong>
                <p v-if="matched.length">‘{{ matched.map(i => displayText(i.title)).join('’, ‘') }}’ 작업을 해본 경험이 있어요.</p>
                <p v-if="connection && similar.length === 1">{{ connection }}</p>
                <p v-else-if="similar.length">‘{{ similar.map(i => displayText(i.title)).join('’, ‘') }}’ 작업과 비슷한 경험이 있어요.</p>
                <p v-else-if="!matched.length">공개한 경력에서 이번 작업과 관련된 내용을 찾았어요.</p>
              </div>
              <div v-if="quotes.length" class="quote">
                <strong>개발자가 작성한 경험</strong>
                <p v-for="quote in quotes" :key="quote">“{{ quote }}”</p>
              </div>
              <div v-if="missing.length || notes.length" class="verify-items">
                <strong>확인이 필요한 부분</strong>
                <p v-if="missing.length">‘{{ missing.map(i => displayText(i.title)).join('’, ‘') }}’ 경험은 확인되지 않았어요.</p>
                <p v-for="note in notes" :key="note">{{ note }}</p>
              </div>
              <div v-for="exp in candidate.citedExperiences" :key="exp.sourceId" class="source-row">
                <details><summary>경험 원문 · {{ displayText(exp.title) }}</summary>
                <p v-for="(line,n) in exp.descriptions" :key="n">{{ line }}</p></details>
              </div>
            </template>
            <template v-else>
              <div v-if="candidate.experienceTitles.length"><strong>등록한 경험</strong> {{ candidate.experienceTitles.join(' · ') }}</div>
              <span>담당 업무 확인 필요</span>
            </template>
            <details v-if="candidate.keywordCount && candidate.matchPercent != null">
              <summary>공고와 겹치는 키워드</summary>
              <p>공고 키워드 {{ candidate.keywordCount }}개 중 {{ candidate.matchedKeywords?.length ?? 0 }}개 일치</p>
              <p v-if="candidate.matchedKeywords?.length">{{ candidate.matchedKeywords.join(' · ') }}</p>
            </details>
            <small>예산과 착수일은 협의가 필요해요.</small>
          </div>
          <form v-if="canManage && recipient === candidate.memberId && canRequestCandidate(candidate)"
            class="fields" @submit.prevent="send(candidate)">
            <label>지원 요청 메시지<textarea v-model="message" rows="3" maxlength="4000" required /></label>
            <ResponseHoursField v-model="responseHours" :disabled="busy" />
            <div class="actions"><button class="primary" :disabled="busy || !message.trim() || !validResponseHours(responseHours)">지원 요청 보내기</button><button type="button" :disabled="busy" @click="recipient = ''">닫기</button></div>
          </form>
          <div class="gallery-card-actions">
            <RouterLink class="button-link"
              :to="{ name: 'developer-portfolio', params: { memberId: candidate.memberId }, query: candidate.recommendationSource === 'PROFILE' ? { posting: id } : { posting: id, recommendationRun: job.aiRunId } }">프로필</RouterLink>
            <RouterLink v-if="candidate.application" class="button-link"
              :to="{ name: 'posting-applicants', params: { id }, query: { application: candidate.application.applicationId } }">
              {{ applicationLabels[candidate.application.status] ?? '지원서 보기' }}
            </RouterLink>
            <RouterLink v-else-if="candidate.supportRequest" class="button-link"
              :to="{ name: 'support-requests', query: { box: 'sent', posting: id, request: candidate.supportRequest.invitationId } }">
              {{ supportRequestLabels[candidate.supportRequest.status] ?? '지원 요청 보기' }}
            </RouterLink>
            <button v-if="canManage && recipient !== candidate.memberId && canRequestCandidate(candidate)" type="button"
              class="primary" :disabled="busy" @click="openRequest(candidate.memberId)">{{ candidate.supportRequest ? '다시 지원 요청' : '지원 요청' }}</button>
          </div>
        </article>
      </div>
    </section>
    <template v-if="!pending">
      <p v-if="!canManage" class="muted">모집 중인 공고만 추천과 지원 요청이 가능해요.</p>
      <section v-else-if="result.eligibleCandidateCount === 0 && !candidates.length" class="panel no-result" role="status">
        <h2>지금 추천 가능한 개발자가 없어요</h2>
        <div class="center-buttons">
          <button type="button" :disabled="busy" @click="reload">다시 확인</button>
          <RouterLink class="button-link primary" :to="{name:'developer-directory'}">개발자 둘러보기</RouterLink>
        </div>
      </section>
      <section v-else-if="policy && !candidates.length" class="panel start-recommend">
        <div>
          <h2><HelpTip label="추천 인원"><template #anchor>개발자 추천받기</template>공고에 맞는 개발자를 한 번에 최대 3명까지 추천해요.</HelpTip></h2>
          <div class="consent-line">
            <label><input v-model="consent" type="checkbox">AI 추천을 위한 데이터 이용에 동의합니다.</label>
            <DataNotice title="이용 안내">{{ policy.content }}</DataNotice>
          </div>
        </div>
        <button type="button" class="primary" :disabled="!consent || busy" @click="start(consent)">{{ job ? '다시 추천받기' : '추천받기' }}</button>
      </section>
    </template>
  </template>
</template>

<style scoped>
.recommendation-heading,.name-row,.profile-line,.fit > div { display:flex; align-items:center; justify-content:space-between; flex-wrap:wrap; gap:8px 12px; }
.recommendation-heading h2,.candidate-gallery p { margin:0; }
.recommendations { margin-block:24px 32px; overflow-wrap:anywhere; }
.fit-guide { margin-top:4px; color:var(--muted); font-size:14px; line-height:1.7; }
.fit-guide p { margin:6px 0 0; }
.recommendations summary { cursor:pointer; }
.candidate-gallery { margin-top:18px; gap:20px; grid-template-columns:repeat(auto-fit,minmax(min(100%,296px),1fr)); }
.candidate-gallery > :only-child { max-width:660px; }
.candidate-gallery .gallery-card { gap:20px; padding:clamp(16px,2vw,24px); line-height:1.6; }
.identity { display:grid; gap:12px; }
.name-row { justify-content:flex-start; gap:8px 10px; }
.name-row .gallery-card-title { font-size:21px; letter-spacing:-.03em; }
.name-row .badge { margin-left:auto; }
.avatar { display:grid; place-items:center; width:34px; height:34px; background:var(--soft); border-radius:50%; }
.profile-line { font-size:15px; gap:4px 12px; }
.rating { font-size:14px; color:var(--green-text); }
.candidate-gallery .gallery-tags .badge { background:var(--soft); color:var(--ink); padding:4px 9px; font-weight:500; }
.fit { padding:15px 17px; border-radius:12px; background:#f1f7f5; font-size:15px; display:grid; gap:7px; }
.fit > div span { font-size:22px; font-weight:700; color:var(--green-text); line-height:1.2; }
.fit progress { display:block; width:100%; height:6px; border:none; border-radius:6px; overflow:hidden; background:#dae8e2; appearance:none; margin:3px 0 5px; }
.fit progress::-webkit-progress-bar { background:#dae8e2; }
.fit progress::-webkit-progress-value { background:var(--green-text); border-radius:6px; }
.fit progress::-moz-progress-bar { background:var(--green-text); }
.stack-match { font-size:14px; }
.stack-match summary { font-weight:600; color:var(--green-text); }
.stack-match p { margin-top:6px; }
.stack-match small { display:block; margin-top:8px; }
.candidate-gallery small { color:var(--muted); font-size:14px; }
.posting-links { display:flex; flex-wrap:wrap; gap:8px 18px; margin-top:10px; }
.start-recommend,.consent-line,.no-result .center-buttons { display:flex; align-items:center; gap:10px 16px; flex-wrap:wrap; }
.start-recommend { justify-content:space-between; }
.start-recommend h2 { margin:0 0 8px; }
.start-recommend > button { padding:12px 26px; }
.no-result,.modal h2 { text-align:center; }
.no-result .center-buttons { justify-content:center; }
.experience { display:grid; gap:6px; }
.experience small { color:var(--muted); }
.panel .info-block { margin:14px 0; }
.no-result { display:grid; gap:14px; padding-block:36px; }
.candidate-gallery .primary { margin-left:auto; }
@media(max-width:640px){ .start-recommend > button { width:100%; } }
.notice-copy { line-height:1.8; white-space:pre-line; word-break:keep-all; }
.candidate-gallery .candidate-evidence { display:grid; gap:16px; padding:0; border:0; font-size:15px; line-height:1.7; }
.candidate-evidence strong { display:block; margin-bottom:6px; font-size:15px; line-height:1.5; }
.candidate-evidence p { white-space:pre-line; word-break:keep-all; overflow-wrap:anywhere; }
.candidate-evidence p + p,.candidate-evidence details p { margin-top:6px; }
.candidate-evidence .quote { background:var(--soft); padding:14px 16px; border-radius:10px; }
.candidate-evidence .quote strong { color:var(--muted); font-size:13px; }
.candidate-evidence .verify-items { color:var(--muted); font-size:14px; }
.verify-items strong { color:var(--ink); }
.candidate-evidence summary { font-size:14px; font-weight:600; }
.candidate-evidence .source-row + .source-row,.candidate-evidence .source-row + details { margin-top:-6px; }
.candidate-gallery .gallery-card-actions { padding-top:16px; border-top:1px solid var(--border); }
@media(max-width:640px) {
  .candidate-gallery .gallery-card { gap:16px; }
  .fit,.candidate-evidence .quote { padding:13px; }
  .name-row .gallery-card-title { font-size:19px; }
}
</style>

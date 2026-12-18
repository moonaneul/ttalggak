<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRoute } from 'vue-router'
import GalleryCard from '../GalleryCard.vue'
import { applicationLabels } from '../recruitment'
import { canRequestCandidate, defaultResponseHours, supportRequestLabels, validResponseHours, type Candidate } from './matching-api'
import { useRecommendations } from './useRecommendations'

const id = String(useRoute().params.id)
const { posting, result, policy, consent, canManage, busy, pending, error, notice, reload, start, invite } = useRecommendations(id)
const recipient = ref('')
const message = ref('')
const responseHours = ref<number | null>(defaultResponseHours)
const job = computed(() => result.value?.job)
const modelUnavailable = computed(() => ['AI_SERVICE_NOT_CONFIGURED', 'MODEL_NOT_CONFIGURED', 'MODEL_UNAVAILABLE']
  .includes(job.value?.error?.code ?? ''))
const itemTitle = (itemId: string) => posting.value?.items.find(item => item.itemId === itemId)?.title ?? '요구 항목 #' + itemId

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
    <div><RouterLink :to="{ name: 'postings' }" class="text-link">내 공고</RouterLink><h1>공고별 개발자 추천</h1></div>
    <button v-if="posting || error" type="button" :disabled="busy" @click="reload">새로고침</button>
  </header>
  <p v-if="error" class="error" role="alert">{{ error }}</p>
  <p v-if="notice" class="message" role="status">{{ notice }}</p>
  <p v-if="busy && !posting" role="status">공고를 불러오는 중…</p>

  <template v-if="posting && result">
    <section class="panel">
      <h2>{{ posting.title }}</h2>
      <p>{{ posting.brief }}</p>
      <RouterLink :to="{ name: 'posting-applicants', params: { id } }" class="text-link">이 공고의 지원자 확인</RouterLink>
      <RouterLink :to="{ name: 'support-requests', query: { box: 'sent', posting: id } }" class="text-link">이 공고에 보낸 지원 요청</RouterLink>
    </section>

    <p v-if="pending" class="panel" role="status">AI가 이 공고의 요구 항목에 맞는 개발자를 찾고 있어요.</p>
    <template v-else>
      <p v-if="job?.status === 'FAILED'" class="error" role="status">{{ modelUnavailable ? '추천 AI에 연결할 수 없어요. 이 공고의 지원자는 계속 확인할 수 있어요.' : '추천을 완료하지 못했어요. 다시 실행하거나 이 공고의 지원자를 확인할 수 있어요.' }}</p>
      <p v-else-if="job?.status === 'STALE'" class="message">공고나 후보 정보가 바뀌었어요. 최신 기준으로 추천을 다시 실행해 주세요.</p>
      <p v-else-if="job?.status === 'SUCCEEDED' && !result.developers.length" class="panel">현재 공고 조건에 맞는 후보가 없어요.</p>
      <p v-if="!canManage" class="muted">모집 중인 공고에서 추천과 지원 요청을 진행할 수 있어요.</p>
      <section v-else-if="policy" class="panel fields">
        <h2>{{ job ? '추천 다시 실행' : 'AI 추천 받기' }}</h2>
        <p>AI가 공고의 요구 항목과 추천에 동의한 개발자의 프로필을 바탕으로 후보를 제안해요.</p>
        <details><summary>추천 데이터 이용 안내</summary><p>{{ policy.content }}</p></details>
        <label class="check"><input v-model="consent" type="checkbox">개발자 추천을 위한 데이터 이용에 동의합니다.</label>
        <div><button type="button" class="primary" :disabled="!consent || busy" @click="start">AI 추천 실행</button></div>
      </section>
    </template>

    <section v-if="!pending && job?.status === 'SUCCEEDED' && result.developers.length">
      <h2>추천 후보 {{ result.developers.length }}명</h2>
      <p v-if="result.coverageLimited" class="muted">추천 대상 {{ result.eligibleCandidateCount }}명 중 {{ result.consideredCandidateCount }}명을 검토했어요.</p>
      <div class="gallery-grid candidate-gallery">
        <GalleryCard v-for="candidate in result.developers" :key="candidate.memberId" kind="developer"
          :title="candidate.nickname">
          <p v-if="candidate.headline">{{ candidate.headline }}</p>
          <ul v-if="candidate.skills.length" class="gallery-tags" aria-label="보유 기술">
            <li v-for="skill in candidate.skills" :key="skill" class="badge">{{ skill }}</li>
          </ul>
          <p v-if="candidate.experienceTitles.length">관련 경험 {{ candidate.experienceTitles.join(', ') }}</p>
          <details v-if="candidate.reasons.length || candidate.matchedItemIds.length || candidate.unverifiedItemIds.length">
            <summary>추천 근거</summary>
            <ul v-if="candidate.reasons.length"><li v-for="reason in candidate.reasons" :key="reason">{{ reason }}</li></ul>
            <p v-if="candidate.matchedItemIds.length">연관 항목 {{ candidate.matchedItemIds.map(itemTitle).join(', ') }}</p>
            <p v-if="candidate.unverifiedItemIds.length">추가 확인 항목 {{ candidate.unverifiedItemIds.map(itemTitle).join(', ') }}</p>
          </details>
          <form v-if="canManage && recipient === candidate.memberId && canRequestCandidate(candidate)"
            class="fields" @submit.prevent="send(candidate)">
            <label>지원 요청 메시지<textarea v-model="message" rows="3" maxlength="4000" required /></label>
            <label>응답 기한 (시간)<input v-model.number="responseHours" type="number" min="1" max="8760" step="1" required :disabled="busy"></label>
            <small>기본 48시간이며 공고 모집 마감을 넘길 수 없어요.</small>
            <div class="actions"><button class="primary" :disabled="busy || !message.trim() || !validResponseHours(responseHours)">지원 요청 보내기</button><button type="button" :disabled="busy" @click="recipient = ''">닫기</button></div>
          </form>
          <template #actions>
            <RouterLink class="button-link"
              :to="{ name: 'developer-portfolio', params: { memberId: candidate.memberId }, query: { posting: id, recommendationRun: job.aiRunId } }">프로필·프로젝트</RouterLink>
            <RouterLink v-if="candidate.application" class="button-link"
              :to="{ name: 'posting-applicants', params: { id }, query: { application: candidate.application.applicationId } }">
              {{ applicationLabels[candidate.application.status] ?? '지원서 보기' }}
            </RouterLink>
            <RouterLink v-else-if="candidate.supportRequest" class="button-link"
              :to="{ name: 'support-requests', query: { box: 'sent', posting: id, request: candidate.supportRequest.invitationId } }">
              {{ supportRequestLabels[candidate.supportRequest.status] ?? '지원 요청 보기' }}
            </RouterLink>
            <button v-if="canManage && recipient !== candidate.memberId && canRequestCandidate(candidate)" type="button"
              :disabled="busy" @click="openRequest(candidate.memberId)">{{ candidate.supportRequest ? '다시 지원 요청' : '지원 요청' }}</button>
          </template>
        </GalleryCard>
      </div>
    </section>
  </template>
</template>

<style scoped>
.candidate-gallery { margin-top: 14px; }
.candidate-gallery details ul { padding-inline-start: 20px; }
</style>

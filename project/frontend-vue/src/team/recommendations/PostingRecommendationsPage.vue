<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRoute } from 'vue-router'
import GalleryCard from '../GalleryCard.vue'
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
const itemTitle = (itemId: string) => posting.value?.items.find(item => item.itemId === itemId)?.title ?? '요구 항목 #' + itemId

function openRequest(id: string) {
  recipient.value = id
  message.value = ''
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

    <form class="panel fields" @submit.prevent="manualMessage = ''; findDeveloper(lookup)">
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

    <section v-if="!pending && job?.status === 'SUCCEEDED' && result.developers.length">
      <h2>추천 후보 {{ result.developers.length }}명</h2>
      <p class="muted">후보 수는 검색에서 고른 인원입니다. AI는 요구사항별로 선별한 경험 원문을 검토합니다.</p>
      <p v-if="result.coverageLimited" class="muted">추천 대상 {{ result.eligibleCandidateCount }}명 중 관련성 상위 {{ result.consideredCandidateCount }}명을 추천 분석 후보로 골랐어요.</p>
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
          <form v-if="canManage && recipient === candidate.memberId && !hasSent(candidate.memberId)"
            class="fields" @submit.prevent="invite(candidate.memberId, message.trim())">
            <label>지원 요청 메시지<textarea v-model="message" rows="3" maxlength="4000" required /></label>
            <div class="actions"><button class="primary" :disabled="busy || !message.trim()">지원 요청 보내기</button><button type="button" :disabled="busy" @click="recipient = ''">닫기</button></div>
          </form>
          <template #actions>
            <RouterLink class="button-link"
              :to="{ name: 'developer-portfolio', params: { memberId: candidate.memberId }, query: { posting: id } }">프로필·프로젝트</RouterLink>
            <span v-if="hasSent(candidate.memberId)" class="badge" role="status">요청 보냄</span>
            <button v-else-if="canManage && recipient !== candidate.memberId" type="button"
              :disabled="busy" @click="openRequest(candidate.memberId)">지원 요청</button>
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

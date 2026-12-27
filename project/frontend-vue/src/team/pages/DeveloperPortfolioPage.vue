<script setup lang="ts">
import { displayText } from "../display-label"
import { computed, onMounted, ref } from 'vue'
import { ArrowLeft } from 'lucide-vue-next'
import { useRoute, type RouteLocationRaw } from 'vue-router'
import PortfolioSupportRequest from '../PortfolioSupportRequest.vue'
import PostingReport from '../PostingReport.vue'
import ExperienceCard from '../ExperienceCard.vue'
import PublicFeedback from '../PublicFeedback.vue'
import { canStartTrade } from '../access'
import { useAuthStore } from '../auth-store'
import { ApiError, developerProfile, type DeveloperProfile } from '../change-api'
import { getApplication } from '../recruitment'

const ratingText = ref('')
const route = useRoute()
const auth = useAuthStore()
const memberId = String(route.params.memberId)
const numericId = (value: unknown) => typeof value === 'string' && /^[1-9][0-9]{0,18}$/.test(value) ? value : undefined
const applicationId = numericId(route.query.application)
const recommendationPostingId = numericId(route.query.posting)
const recommendationRunId = numericId(route.query.recommendationRun)
const requestPostingId = numericId(route.query.requestPosting) ?? recommendationPostingId
const directoryQuery = typeof route.query.q === 'string' ? route.query.q.slice(0, 100) : undefined
const canRequest = computed(() => !applicationId && auth.member?.memberId !== memberId && canStartTrade(auth.member)
  && profile.value?.isPublic && profile.value.matchingOptIn && profile.value.availableForNewWork)
const requesting = ref(false)
const profile = ref<DeveloperProfile | null>(null)
const canReport = computed(() => !applicationId && auth.member?.accountType === 'USER' && auth.member.memberId !== memberId
  && profile.value?.isPublic && profile.value.matchingOptIn)
const applicationPostingId = ref<string>()
const loading = ref(true)
const error = ref('')

const back = computed<{ to: RouteLocationRaw; label: string }>(() => {
  if (applicationPostingId.value) {
    const query = { application: applicationId }
    if (auth.member?.memberId === memberId) return { to: { name: 'applications', query }, label: '내 지원' }
    return {
      to: { name: 'posting-applicants', params: { id: applicationPostingId.value }, query },
      label: '지원서',
    }
  }
  if (applicationId) return { to: { name: 'postings' }, label: '내 공고' }
  if (recommendationPostingId) {
    return { to: { name: 'posting-recommendations', params: { id: recommendationPostingId } }, label: '추천 후보' }
  }
  return auth.member?.memberId === memberId && route.query.from !== 'directory'
    ? { to: { name: 'profile' }, label: '내 프로필 편집' }
    : { to: { name: 'developer-directory', query: { q: typeof route.query.q === 'string' ? route.query.q : undefined } }, label: '개발자 탐색' }
})

async function load() {
  try {
    if (applicationId) {
      const application = await getApplication(applicationId)
      if (application.applicantId === memberId) {
        applicationPostingId.value = application.postingId
        profile.value = application.profileSnapshot ?? null
      }
    } else {
      profile.value = await developerProfile(memberId)
    }
  } catch (cause) {
    if (!(cause instanceof ApiError && cause.status === 404)) error.value = '프로필을 불러오지 못했어요.'
  } finally {
    loading.value = false
  }
}
onMounted(load)
</script>

<template>
  <div class="portfolio-page">
    <RouterLink :to="back.to" class="text-link portfolio-back"><ArrowLeft :size="16" aria-hidden="true" />{{ back.label }}</RouterLink>
    <p v-if="loading" role="status">프로필을 불러오는 중…</p>
    <p v-else-if="error" class="error" role="alert">{{ error }}</p>
    <template v-else-if="profile">
      <section class="panel portfolio-profile">
        <p v-if="profile.field" class="muted">{{ profile.field }}</p>
        <h1>{{ profile.headline || '개발자 프로필' }}</h1>
        <p v-if="ratingText && !requesting" class="portfolio-rating">{{ ratingText }}</p>
        <p v-if="applicationId" class="muted">지원 당시 프로필</p>
        <p v-if="!requesting && profile.bio" class="gallery-description">{{ displayText(profile.bio) }}</p>
        <ul v-if="!requesting && profile.skills?.length" class="gallery-tags" aria-label="보유 기술">
          <li v-for="skill in profile.skills" :key="skill.skillId" class="badge">{{ skill.name }}</li>
        </ul>
        <PortfolioSupportRequest v-if="canRequest" v-model:expanded="requesting" :member-id="memberId" :directory-query="directoryQuery"
          :initial-posting="requestPostingId" :initially-open="route.query.request === 'yes'"
          :recommendation-posting="recommendationPostingId" :recommendation-run="recommendationRunId">
          <PostingReport v-if="canReport" :key="memberId" :member-id="memberId" />
        </PortfolioSupportRequest>
        <PostingReport v-else-if="canReport"
          :key="memberId" :member-id="memberId" />
      </section>
      <section v-if="!requesting" class="portfolio-projects" aria-labelledby="portfolio-projects-title">
        <h2 id="portfolio-projects-title">작업 프로젝트</h2>
        <div v-if="profile.experiences?.length" class="gallery-grid">
          <ExperienceCard v-for="experience in profile.experiences" :key="experience.experienceId" :experience="experience" />
        </div>
        <p v-else class="panel">등록한 프로젝트가 없어요.</p>
      </section>
      <PublicFeedback v-if="!requesting && (applicationId || (profile.isPublic && profile.matchingOptIn)) && auth.member"
        @score="(avg, count, sample) => ratingText = avg != null && count ? '★ ' + avg.toFixed(1) + ' / 5　·　평가 ' + count + '건' : sample || '등록된 별점 없음'"
        :key="memberId" :member="memberId" :label="applicationId ? '현재 공개된 후기' : '거래를 마치고 받은 후기'" inline />
    </template>
    <p v-else class="panel" role="status">볼 수 있는 프로필이 없어요.</p>
  </div>
</template>

<style scoped>
.portfolio-rating { color:#8b570c; font-size:16px; font-weight:750; margin:10px 0; }
.portfolio-page, .portfolio-profile, .portfolio-projects { display: grid; gap: 14px; }
.portfolio-profile { margin-bottom: 4px; overflow-wrap: anywhere; }
.portfolio-back { display: inline-flex; align-items: center; gap: 6px; width: fit-content; }
</style>

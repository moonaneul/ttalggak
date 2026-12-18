<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { ArrowLeft } from 'lucide-vue-next'
import { onBeforeRouteLeave, useRoute, type RouteLocationRaw } from 'vue-router'
import PersonMark from '../PersonMark.vue'
import PublicFeedback from '../PublicFeedback.vue'
import { getRecommendation } from '../recommendations/matching-api'
import { leavePortfolio } from '../recommendations/useCandidateReturn'
import { onProfileReturn, watchPublicVersions } from '../recommendations/profileUpdates'
import PortfolioSupportRequest from '../PortfolioSupportRequest.vue'
import PostingReport from '../PostingReport.vue'
import ExperienceCard from '../ExperienceCard.vue'
import { canStartTrade } from '../access'
import { useAuthStore } from '../auth-store'
import { ApiError, developerProfile, type DeveloperProfile } from '../change-api'
import { getApplication } from '../recruitment'

const route = useRoute()
const auth = useAuthStore()
const memberId = String(route.params.memberId)
const numericId = (value: unknown) => typeof value === 'string' && /^[1-9][0-9]{0,18}$/.test(value) ? value : undefined
const applicationId = numericId(route.query.application)
const recommendationPostingId = numericId(route.query.posting)
const requestPostingId = numericId(route.query.requestPosting) ?? recommendationPostingId
const directoryQuery = typeof route.query.q === 'string' ? route.query.q.slice(0, 100) : undefined
const canRequest = computed(() => !applicationId && auth.member?.memberId !== memberId && canStartTrade(auth.member)
  && profile.value?.isPublic && profile.value.matchingOptIn && profile.value.availableForNewWork)
const profile = ref<DeveloperProfile | null>(null)
const applicationPostingId = ref<string>()
const loading = ref(true)
const error = ref('')
const nickname = ref('')
const preview = computed(() => !applicationId && auth.member?.memberId === memberId)
const displayName = computed(() => applicationId ? '개발자 #' + memberId : nickname.value || '개발자 #' + memberId)
const fieldLabels: Record<string, string> = {
  WEB: '웹 개발', BACKEND: '백엔드 개발', FRONTEND: '프론트엔드 개발', FULLSTACK: '풀스택 개발',
}
let sequence = 0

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

let validating = false
let opened = false
async function load(silent = false) {
  const run = ++sequence
  validating = true
  if (!silent) {
    loading.value = true
    profile.value = null
    nickname.value = error.value = ''
  }
  try {
    if (applicationId) {
      // Never supplement a submitted application with later edits or current reviews.
      const application = await getApplication(applicationId)
      if (run !== sequence) return
      if (application.applicantId === memberId) {
        applicationPostingId.value = application.postingId
        profile.value = application.profileSnapshot ?? null
      }
    } else {
      const linked = recommendationPostingId && route.query.source !== 'lookup'
      const [current, recommendations] = await Promise.all([
        developerProfile(memberId),
        recommendationPostingId && linked ? getRecommendation(recommendationPostingId).catch(() => null) : null,
      ])
      if (run !== sequence) return
      if (!current || current.memberId !== memberId) {
        profile.value = null
        nickname.value = ''
        return
      }
      const candidate = recommendations?.job?.status === 'SUCCEEDED'
        ? recommendations.developers.find(row => row.memberId === memberId) : undefined
      nickname.value = preview.value ? auth.member?.nickname ?? '' : candidate?.nickname ?? ''
      profile.value = current
      opened = true
    }
  } catch (cause) {
    if (run !== sequence) return
    profile.value = null
    nickname.value = ''
    if (!(cause instanceof ApiError && cause.status === 404)) error.value = '프로필을 불러오지 못했어요.'
  } finally {
    if (run === sequence) {
      validating = false
      loading.value = false
    }
  }
}
onBeforeRouteLeave(to => leavePortfolio(to.name, to.params.id))
onMounted(() => load())
onProfileReturn(() => load(!!profile.value && !applicationId), () => {
  if (!validating && !applicationId && profile.value) void load(true)
})
watchPublicVersions(
  () => opened && !applicationId && !preview.value ? [memberId] : [],
  visible => {
    if (!visible.has(memberId)) {
      // Invalidate an older read as well as the content already on screen.
      sequence++
      validating = loading.value = false
      profile.value = null
      nickname.value = ''
    } else if (!validating && visible.get(memberId) !== profile.value?.rowVersion) {
      void load(true)
    }
  },
)
onUnmounted(() => { sequence++ })
</script>

<template>
  <div class="portfolio-page">
    <RouterLink :to="back.to" class="text-link portfolio-back"><ArrowLeft :size="16" aria-hidden="true" />{{ back.label }}</RouterLink>
    <p v-if="loading" role="status">프로필을 불러오는 중…</p>
    <p v-else-if="error" class="error" role="alert">{{ error }} <button type="button" @click="load()">다시 불러오기</button></p>
    <template v-else-if="profile">
      <section class="panel portfolio-profile">
        <header class="person-heading">
          <PersonMark v-if="nickname" :name="nickname" :size="56" />
          <div>
            <h1>{{ displayName }}</h1>
            <p class="muted">{{ applicationId ? '지원 당시 프로필' : preview ? '내 프로필 미리보기' : '공개 프로필' }}</p>
          </div>
          <span v-if="!applicationId && !preview" class="badge availability">{{ profile.availableForNewWork ? '새 작업 가능' : '새 작업 마감' }}</span>
        </header>
        <p v-if="preview" class="preview-note">{{ profile.isPublic && profile.matchingOptIn ? '공개와 추천 참여를 켰어요. 저장된 프로젝트와 포트폴리오 링크도 함께 보여요.' : '나만 볼 수 있는 미리보기예요. 다른 회원이 보려면 공개와 AI 추천 참여를 모두 켜 주세요.' }}</p>
        <p v-if="applicationId" class="preview-note">지원서를 제출할 때 저장된 내용이에요. 이후 수정한 프로필은 반영되지 않아요.</p>
        <div class="profile-intro">
          <p v-if="profile.field" class="muted">{{ fieldLabels[profile.field] || profile.field }}</p>
          <p v-if="profile.headline" class="headline">{{ profile.headline }}</p>
        </div>
        <p v-if="profile.bio" class="gallery-description">{{ profile.bio }}</p>
        <ul v-if="profile.skills?.length" class="gallery-tags" aria-label="보유 기술">
          <li v-for="skill in profile.skills" :key="skill.skillId" class="badge">{{ skill.name }}</li>
        </ul>
        <PortfolioSupportRequest v-if="canRequest" :member-id="memberId" :directory-query="directoryQuery"
          :initial-posting="requestPostingId" :initially-open="route.query.request === 'yes'" />
        <PostingReport v-if="!applicationId && auth.member?.accountType === 'USER' && auth.member.memberId !== memberId && profile.isPublic && profile.matchingOptIn"
          :key="memberId" :member-id="memberId" />
      </section>
      <section class="portfolio-projects" aria-labelledby="portfolio-projects-title">
        <h2 id="portfolio-projects-title">작업 프로젝트</h2>
        <div v-if="profile.experiences?.length" class="gallery-grid">
          <ExperienceCard v-for="experience in profile.experiences" :key="experience.experienceId" :experience="experience" />
        </div>
        <p v-else class="panel">등록한 프로젝트가 없어요.</p>
      </section>
      <PublicFeedback v-if="!applicationId && profile.isPublic && profile.matchingOptIn" :key="memberId" :member="memberId" label="공개 후기" />
    </template>
    <div v-else class="panel fields">
      <p role="status">볼 수 있는 프로필이 없어요.</p>
      <button v-if="!applicationId" type="button" @click="load()">공개 상태 다시 확인</button>
    </div>
  </div>
</template>

<style scoped>
.portfolio-page, .portfolio-profile, .portfolio-projects { display: grid; gap: 14px; }
.portfolio-profile { margin-bottom: 4px; overflow-wrap: anywhere; }
.portfolio-back { display: inline-flex; align-items: center; gap: 6px; width: fit-content; }
.portfolio-page { gap:20px; }
.portfolio-page .portfolio-profile { gap:16px; }
.portfolio-back { min-height:40px; color:var(--reading); font-size:15px; max-width:100%; }
.person-heading { display:flex; flex-wrap:wrap; align-items:center; gap:12px; }
.person-heading > div { flex:1 1 140px; min-width:0; }
.person-heading h1 { margin:0; font-size:26px; overflow-wrap:anywhere; }
.person-heading .muted { margin-top:2px; font-size:14px; }
.profile-intro { border-top:1px solid var(--line); padding-top:16px; }
.profile-intro .headline { font-size:20px; font-weight:700; line-height:1.45; text-wrap:pretty; }
.portfolio-profile .gallery-description { line-height:1.75; font-size:16px; overflow-wrap:anywhere; }
.portfolio-page .availability, .portfolio-page .gallery-tags .badge {
  font-size:14px; line-height:1.45; white-space:normal; overflow-wrap:anywhere; max-width:100%;
}
.preview-note { background:#eff4ff; color:#204477; border-radius:8px; font-size:15px; padding:12px 14px; }
@media(max-width:760px){
  .portfolio-back { min-height:44px; }
  .portfolio-page { gap:14px; }
  .portfolio-page .portfolio-profile { gap:12px; }
  .person-heading h1 { font-size:23px; }
  .person-heading .availability { flex-basis:auto; }
}
</style>

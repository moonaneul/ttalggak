<script setup lang="ts">
import { ref, watch } from 'vue'
import { Plus } from 'lucide-vue-next'
import ExperienceCard from './ExperienceCard.vue'
import PersonMark from './PersonMark.vue'
import ProfileVisibility from './ProfileVisibility.vue'
import PublicFeedback from './PublicFeedback.vue'
import { useProfileEditor } from './useProfileEditor'

const {
  publicationIssue, auth, profile, policy, draft, loading, busy, stale, message, error, dirty, changeSummary, load,
  skillQuery, skillResults, skillError, selected, selectSkill, searching, findSkills, submitProfile,
  experience, editing, editorOpen, deleteId, editExperience, submitExperience, removeExperience, cancelEdit,
} = useProfileEditor()
const titleField = ref<HTMLInputElement>()
const projectHeading = ref<HTMLElement>()
const recovery = ref<HTMLElement>()
const feedback = ref<HTMLElement>()
const baseError = ref<HTMLElement>()
const projectError = ref<HTMLElement>()
const changes = ref<HTMLElement>()
watch(editorOpen, open => (open ? titleField : projectHeading).value?.focus(), { flush: 'post' })
watch([error, message, loading], () => {
  if (loading.value) return
  if (recovery.value) { recovery.value.focus(); return }
  const notice = error.value ? baseError.value ?? projectError.value : changes.value ?? feedback.value
  notice?.scrollIntoView({ block: 'nearest', behavior: 'instant' })
}, { flush: 'post' })
</script>

<template>
  <div class="profile-page">
    <header class="page-head">
      <div><h1>개발자 프로필</h1><p class="muted">{{ profile ? '상대방에게 보일 소개와 프로젝트를 관리하세요.' : '한 줄 소개와 개발 분야를 먼저 저장해 주세요. 그다음 프로젝트를 추가할 수 있어요.' }}</p></div>
      <RouterLink v-if="profile && auth.member" class="button-link"
        :to="{ name: 'developer-portfolio', params: { memberId: auth.member.memberId } }">프로필 미리보기</RouterLink>
    </header>
    <p v-if="loading" role="status">프로필을 불러오고 있어요.</p>
    <div v-if="!loading && (stale || !policy)" ref="recovery" class="account-panel recovery" tabindex="-1">
      <p class="account-error" role="alert">{{ error }}</p>
      <div class="profile-actions">
        <button v-if="dirty && stale" class="primary" type="button" @click="load(true)">입력 유지하고 최신 정보 확인</button>
        <button type="button" @click="load()">{{ dirty && stale ? '편집 내용을 버리고 최신 정보 불러오기' : '다시 불러오기' }}</button>
      </div>
    </div>
    <div v-if="changeSummary.length" ref="changes" class="recovery">
      <p v-for="line in changeSummary" :key="line">{{ line }}</p>
    </div>

    <template v-if="!loading && policy">
      <form class="account-panel profile-base" @submit.prevent="submitProfile">
        <header class="identity">
          <PersonMark v-if="auth.member" :name="auth.member.nickname" />
          <div><h2>기본 정보</h2><p class="muted">{{ auth.member?.nickname }}</p></div>
          <span v-if="profile" class="badge">{{ profile.isPublic && profile.matchingOptIn ? '공개 설정 켜짐' : '나만 보기' }}</span>
        </header>
        <fieldset :disabled="busy || stale" class="profile-fields">
          <label>한 줄 소개 <input v-model="draft.headline" required maxlength="120" placeholder="예: 식당 예약과 주문 관리 화면을 만들어요"></label>
          <label>개발 분야 <input v-model="draft.field" required maxlength="40" placeholder="예: 웹 개발"></label>
          <label>자기소개 <textarea v-model="draft.bio" placeholder="잘하는 일과 협업 방식을 소개해 주세요." maxlength="4000" rows="4"></textarea></label>

          <div class="profile-fields">
            <label>사용 기술 검색 <input v-model="skillQuery" placeholder="예: Java, Vue" maxlength="100" @keydown.enter.prevent="findSkills"></label>
            <button class="button" type="button" :disabled="searching" @click="findSkills">기술 검색</button>
            <p v-if="skillError" role="alert" class="account-error">{{ skillError }}</p>
            <p v-if="draft.skills.length >= 50" role="status">기술은 최대 50개까지 등록할 수 있어요. 추가하려면 선택한 기술 중 하나를 먼저 제거해 주세요.</p>
            <p v-if="skillResults?.length === 0" role="status">일치하는 기술이 없어요. 검색어를 줄이거나 다른 이름으로 찾아보세요.</p>
            <ul v-if="skillResults?.length" class="skill-list" aria-label="기술 검색 결과">
              <li v-for="skill in skillResults" :key="skill.skillId">
                <button class="button" type="button" :disabled="selected(skill.skillId) || draft.skills.length >= 50"
                        @click="selectSkill(skill)">{{ skill.name }} 추가</button>
              </li>
            </ul>
            <ul v-if="draft.skills.length" class="skill-list" aria-label="선택한 기술">
              <li v-for="skill in draft.skills" :key="skill.skillId">
                <button class="button" type="button"
                        @click="draft.skills = draft.skills.filter(item => item.skillId !== skill.skillId)">{{ skill.name }} 제거</button>
              </li>
            </ul>
          </div>

          <ProfileVisibility :policy="policy" :issue="publicationIssue" :editing="editorOpen" v-model:is-public="draft.isPublic"
            v-model:matching-opt-in="draft.matchingOptIn" v-model:available="draft.availableForNewWork" />
          <div class="save-profile">
            <button class="button primary" type="submit" :disabled="editorOpen || !!publicationIssue">{{ busy && !editorOpen && !deleteId ? '저장 중…' : '프로필 저장' }}</button>
            <span class="profile-note">소개와 기술, 공개 설정을 함께 저장해요.</span>
          </div>
          <p v-if="error && !editorOpen && !deleteId && !stale" ref="baseError" role="alert" class="account-error">{{ error }}</p>
        </fieldset>
      </form>
      <p v-if="message" ref="feedback" role="status" class="save-notice">{{ message }}</p>

      <section class="account-panel" aria-labelledby="experience-title">
        <header class="experience-heading">
          <h2 id="experience-title" tabindex="-1" ref="projectHeading">작업 프로젝트</h2>
          <button v-if="profile && !editorOpen" type="button" :disabled="busy || stale"
            @click="editExperience(null)"><Plus :size="18" aria-hidden="true" />프로젝트 추가</button>
        </header>
        <p v-if="!profile" class="profile-note">프로젝트를 연결할 프로필을 먼저 저장해 주세요. 등록한 프로젝트는 추천 근거로 사용돼요.</p>
        <template v-else>
          <p v-if="!profile.experiences.length && !editorOpen" class="profile-note">등록한 프로젝트가 없어요. 내가 직접 만든 기능을 구체적으로 적으면 의뢰인이 경험을 확인하기 쉬워요.</p>
          <div v-if="profile.experiences.length" class="gallery-grid">
            <ExperienceCard v-for="item in profile.experiences" :key="item.experienceId" :experience="item">
              <template #actions>
                <button class="button" type="button" :disabled="busy || stale || editorOpen"
                        @click="editExperience(item)">수정</button>
                <button class="button" type="button" :disabled="busy || stale || editorOpen || deleteId === item.experienceId"
                        @click="deleteId = item.experienceId">삭제</button>
                <div v-if="deleteId === item.experienceId" class="profile-actions">
                  <span>‘{{ item.title }}’ 프로젝트를 삭제할까요?</span>
                  <button class="button" type="button" :disabled="busy || stale" @click="removeExperience(item)">삭제 확인</button>
                  <button class="button" type="button" :disabled="busy" @click="deleteId = null">취소</button>
                </div>
              </template>
            </ExperienceCard>
          </div>
          <form v-if="editorOpen" class="experience-editor" novalidate @submit.prevent="submitExperience">
            <h3>{{ editing ? '프로젝트 수정' : '프로젝트 추가' }}</h3>
            <fieldset :disabled="busy || stale" class="profile-fields">
              <p class="profile-note">여기서는 이 프로젝트만 저장해요. 소개와 기술을 바꿨다면 위에서 프로필도 저장해 주세요.</p>
              <label>프로젝트명 <input ref="titleField" v-model="experience.title" required maxlength="160"></label>
              <label>담당 역할 <input v-model="experience.roleName" required maxlength="120"></label>
              <label>구현 내용 <textarea v-model="experience.summary" placeholder="예: 예약 가능 시간을 표시하고 중복 예약을 막았습니다." required maxlength="4000" rows="4"></textarea></label>
              <label>시작 월 <input v-model="experience.startMonth" type="month"></label>
              <label v-if="!experience.ongoing">종료 월 <input v-model="experience.endMonth" type="month"></label>
              <label class="account-check"><input v-model="experience.ongoing" type="checkbox"> 진행 중</label>
              <label>포트폴리오 링크 <input v-model="experience.portfolioUrl" type="url" maxlength="1000" aria-describedby="url-note"></label>
              <p id="url-note" class="profile-note">공개 프로필과 지원서에 링크가 포함될 수 있어요. 열람을 허용할 주소만 입력해 주세요.</p>
              <div class="profile-actions">
                <button class="button primary" type="submit">{{ busy ? '저장 중…' : '프로젝트 저장' }}</button>
                <button class="button" type="button" @click="cancelEdit">취소</button>
              </div>
            </fieldset>
          </form>
          <p v-if="error && (editorOpen || deleteId) && !stale" ref="projectError" role="alert" class="account-error">{{ error }}</p>
        </template>
      </section>
      <PublicFeedback v-if="profile?.isPublic && profile.matchingOptIn && auth.member"
        :key="auth.member.memberId + ':' + profile.rowVersion" :member="auth.member.memberId" label="공개 후기" />
    </template>
  </div>
</template>

<style scoped>
.profile-page { overflow-wrap:anywhere; }
.profile-page :is(h2,h3,p) { margin:0; }
.profile-page > p { margin-bottom:16px; }
.profile-page :is(.save-notice, .recovery, .account-error) { scroll-margin-block:24px; }
.profile-page .save-notice, .profile-page .recovery { margin-bottom:16px; padding:14px 18px; color:#145641; background:#ebf8f2; border-radius:10px; }
.profile-page .recovery { display:grid; gap:12px; background:#fff4df; color:#714008; }
.profile-fields { display:grid; gap:14px; border:0; padding:0; margin:0; min-width:0; }
.profile-fields textarea { resize:vertical; min-height:100px; line-height:1.6; }
.profile-fields :is(input:not([type=checkbox]),textarea) { font-weight:450; }
.profile-fields :is(input,textarea)::placeholder { color:#596c88; opacity:1; }
.profile-actions, .skill-list, .identity, .save-profile { display:flex; flex-wrap:wrap; align-items:center; gap:10px; }
.identity { gap:12px; padding-bottom:16px; border-bottom:1px solid var(--line); }
.identity .badge { margin-left:auto; }
.identity h2 { font-size:20px; }
.identity .muted { font-size:15px; }
.skill-list { list-style:none; padding:0; margin:0; }
.skill-list button { overflow-wrap:anywhere; white-space:normal; }
.skill-list[aria-label="선택한 기술"] button { background:#eff4ff; color:var(--blue-dark); border-color:#aec3ed; }
.experience-heading { display:flex; align-items:center; flex-wrap:wrap; justify-content:space-between; gap:12px; }
.experience-editor { display:grid; gap:12px; max-width:740px; width:100%; padding:20px 0 4px; border-top:1px solid var(--line); }
.profile-page .profile-note { color:var(--muted); font-size:15px; }
.profile-base > fieldset { grid-template-columns:minmax(0,1.15fr) minmax(0,1fr); column-gap:32px; }
.profile-base > fieldset > * { grid-column:1; }
.profile-base > fieldset > .privacy-fields { grid-column:2; grid-row:1/8; }
.profile-base .profile-fields .profile-fields { grid-template-columns:minmax(0,1fr) auto; align-items:end; }
.profile-base .profile-fields .profile-fields :is(ul,p) { grid-column:1/-1; }
.profile-base .save-profile { gap:10px 16px; align-self:end; }
.profile-base .save-profile .profile-note { flex:1 1 160px; }
@media(max-width:800px) {
  .profile-base > fieldset { grid-template-columns:minmax(0,1fr); }
  .profile-base > fieldset > .privacy-fields { grid-area:auto; }
  .profile-page :is(button,.button-link) { min-height:44px; }
  .profile-base .save-profile button { width:100%; }
  .profile-base .save-profile .profile-note { text-align:center; }
}
@media(max-width:380px) {
  .profile-base .profile-fields .profile-fields { grid-template-columns:minmax(0,1fr); }
  .identity .badge { margin-left:0; }
}
</style>

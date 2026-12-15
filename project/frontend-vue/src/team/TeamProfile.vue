<script setup lang="ts">
import { computed, inject, onMounted, ref } from 'vue'
import PublicFeedback from './PublicFeedback.vue'
import ExperienceCard from './ExperienceCard.vue'
import { useAuthStore } from './auth-store'
import { useRouter } from 'vue-router'
import {
  ApiError, deleteExperience, myProfile, profilePolicy, saveExperience, saveProfile, searchSkills,
} from './change-api'
import type { DeveloperProfile, Experience, Skill } from './change-api'

const router = useRouter()
const auth = useAuthStore()
const demo = inject('testEnvironment', ref(false))
const profile = ref<DeveloperProfile | null>(null)
const policy = ref<Awaited<ReturnType<typeof profilePolicy>> | null>(null)
const blankProfile = () => ({
  headline: '', bio: '', field: '', skills: [] as Skill[],
  isPublic: false, matchingOptIn: false, availableForNewWork: false,
})
function profileFields(value: DeveloperProfile | null) {
  if (!value) return blankProfile()
  const { headline, bio, field, skills, isPublic, matchingOptIn, availableForNewWork } = value
  return { headline, bio, field, skills: [...skills], isPublic, matchingOptIn, availableForNewWork }
}
const draft = ref(blankProfile())
const loading = ref(true)
const busy = ref(false)
const stale = ref(false)
const message = ref('')
const error = ref('')
const profileChanged = computed(() => JSON.stringify(draft.value) !== JSON.stringify(profileFields(profile.value)))

const skillQuery = ref('')
const skillResults = ref<Skill[] | null>(null)
const searching = ref(false)
const skillError = ref('')
const blankExperience = () => ({
  title: '', roleName: '', summary: '', startMonth: '', endMonth: '', ongoing: false, portfolioUrl: '',
})
const experience = ref(blankExperience())
const editing = ref<Experience | null>(null)
const editorOpen = ref(false)
const deleteId = ref<string | null>(null)
let attempt: { signature: string; key: string } | null = null

function requestKey(action: string, body: unknown) {
  const signature = JSON.stringify([action, body])
  if (attempt?.signature !== signature) attempt = { signature, key: crypto.randomUUID() }
  return attempt.key
}

async function report(cause: unknown) {
  const failure = cause instanceof ApiError ? cause : null
  if (failure?.status === 401) {
    await router.replace({ name: 'login', query: { next: 'profile' } })
    return
  }
  if (failure?.status === 503) {
    error.value = '서버 응답이 늦어 처리 결과를 확인하지 못했어요. 입력한 내용은 이 화면에 남아 있어요. 잠시 후 다시 시도해 주세요.'
    return
  }
  stale.value ||= ['STALE_REVISION', 'POLICY_CHANGED', 'IDEMPOTENCY_EXPIRED'].includes(failure?.code ?? '')
  error.value = stale.value ? '프로필이나 안내가 바뀌었어요. 최신 정보를 다시 불러와 주세요.' : ({
    ACTION_NOT_ALLOWED: '일반 회원으로 로그인하면 프로필을 관리할 수 있어요.',
    VALIDATION_FAILED: '입력값을 확인해 주세요. 포트폴리오는 http 또는 https 주소를 입력해 주세요.',
    NEW_TRADE_NOT_ALLOWED: '현재 계정 상태에서는 추천 참여 또는 신규 작업 가능을 켤 수 없어요.',
    RESOURCE_NOT_FOUND: '선택한 작업 경험을 찾을 수 없어요. 프로필을 다시 불러와 주세요.',
    CSRF_INVALID: '요청을 확인하지 못했어요. 다시 시도해 주세요.',
  } as Record<string, string>)[failure?.code ?? ''] ?? '요청을 완료하지 못했어요. 다시 시도해 주세요.'
}

async function load() {
  loading.value = true
  message.value = error.value = ''
  try {
    const [saved, notices] = await Promise.all([myProfile(), profilePolicy()])
    profile.value = saved
    draft.value = profileFields(saved)
    policy.value = notices
    stale.value = false
    editorOpen.value = false
    deleteId.value = null
    attempt = null
  } catch (cause) {
    await report(cause)
  } finally {
    loading.value = false
  }
}
onMounted(load)

async function run(operation: () => Promise<void>) {
  if (busy.value || stale.value) return
  message.value = error.value = ''
  busy.value = true
  try {
    await operation()
    attempt = null
  } catch (cause) {
    await report(cause)
  } finally {
    busy.value = false
  }
}

async function findSkills() {
  if (searching.value) return
  searching.value = true
  skillError.value = ''
  try {
    skillResults.value = (await searchSkills(skillQuery.value.trim())).items
  } catch (cause) {
    if (cause instanceof ApiError && cause.status === 401) await report(cause)
    else skillError.value = '기술 목록을 불러오지 못했어요. 다시 시도해 주세요.'
  } finally {
    searching.value = false
  }
}

function selected(id: string) {
  return draft.value.skills.some(skill => skill.skillId === id)
}

function selectSkill(skill: Skill) {
  if (selected(skill.skillId) || draft.value.skills.length >= 50) return
  draft.value.skills.push(skill)
}

function submitProfile() {
  const version = policy.value?.version
  if (!version || editorOpen.value) return
  return run(async () => {
    const { headline, bio, field, skills, ...settings } = draft.value
    const payload = {
      headline: headline.trim(), bio: bio.trim(), field: field.trim(), ...settings,
      skills: skills.map(({ skillId }) => ({ skillId })), expectedRowVersion: profile.value?.rowVersion ?? 0,
      consentVersion: version,
    }
    const saved = await saveProfile(payload, requestKey('profile', payload))
    profile.value = saved
    draft.value = profileFields(saved)
    message.value = '프로필을 저장했어요.'
  })
}

function editExperience(existing: Experience | null) {
  editing.value = existing
  experience.value = existing ? {
    title: existing.title, roleName: existing.roleName, summary: existing.summary,
    startMonth: existing.startMonth ?? '', endMonth: existing.endMonth ?? '',
    ongoing: existing.ongoing, portfolioUrl: existing.portfolioUrl ?? '',
  } : blankExperience()
  deleteId.value = null
  editorOpen.value = true
}

function applyExperiences(list: Experience[], version: number) {
  const current = profile.value
  if (!current) return
  profile.value = { ...current, experiences: list, rowVersion: version }
  // An experience write touches the profile once. A larger jump means another edit was saved.
  stale.value = version !== current.rowVersion + 1
  if (stale.value) error.value = '다른 곳에서 프로필도 수정됐어요. 최신 정보를 다시 불러와 주세요.'
}

function submitExperience() {
  const current = profile.value
  if (!current) return
  const entry = experience.value
  if (!entry.ongoing && entry.startMonth && entry.endMonth && entry.endMonth < entry.startMonth) {
    error.value = '종료 월은 시작 월과 같거나 이후여야 해요.'
    return
  }
  return run(async () => {
    const id = editing.value?.experienceId ?? null
    const payload = {
      title: entry.title.trim(), roleName: entry.roleName.trim(), summary: entry.summary.trim(),
      startMonth: entry.startMonth || null, endMonth: entry.ongoing ? null : entry.endMonth || null,
      ongoing: entry.ongoing, portfolioUrl: entry.portfolioUrl.trim() || null,
      expectedVersion: editing.value?.rowVersion ?? current.rowVersion,
    }
    const saved = await saveExperience(id, payload, requestKey('experience:' + (id ?? 'new'), payload))
    applyExperiences(id ? current.experiences.map(item => item.experienceId === id ? saved.experience : item)
      : [...current.experiences, saved.experience], saved.profileRowVersion)
    editorOpen.value = false
    message.value = '작업 경험을 저장했어요.'
  })
}

function removeExperience(item: Experience) {
  const current = profile.value
  if (!current) return
  if (current.isPublic && current.experiences.length === 1) {
    error.value = '마지막 작업 경험을 삭제하려면 먼저 프로필 공개를 해제해 주세요.'
    return
  }
  return run(async () => {
    const result = await deleteExperience(item.experienceId, item.rowVersion,
      requestKey('delete:' + item.experienceId, item.rowVersion))
    applyExperiences(current.experiences.filter(entry => entry.experienceId !== item.experienceId), result.profileRowVersion)
    deleteId.value = null
    message.value = '작업 경험을 삭제했어요.'
  })
}
</script>

<template>
  <div class="profile-page">
    <header class="page-head">
      <div><h1>개발자 프로필</h1><p class="muted">직접 맡은 작업과 구현한 내용을 기록하고, 공개 범위와 추천 참여를 선택하세요.</p></div>
      <RouterLink v-if="profile && auth.member" class="button-link"
        :to="{ name: 'developer-portfolio', params: { memberId: auth.member.memberId } }">프로필 미리보기</RouterLink>
    </header>
    <p v-if="loading" role="status">프로필을 불러오고 있어요.</p>
    <p v-if="message" role="status">{{ message }}</p>
    <p v-if="error" class="account-error" role="alert">{{ error }}</p>
    <button v-if="!loading && (stale || !policy)" class="button" type="button" @click="load">
      {{ profileChanged && stale ? '편집 내용을 버리고 최신 정보 불러오기' : '다시 불러오기' }}
    </button>

    <template v-if="!loading && policy">
      <PublicFeedback v-if="profile?.isPublic && profile.matchingOptIn && auth.member"
        :key="auth.member.memberId + ':' + profile.rowVersion" :member="auth.member.memberId" label="공개 후기" />
      <form class="account-panel profile-base" @submit.prevent="submitProfile">
        <h2>기본 정보</h2>
        <fieldset :disabled="busy || stale" class="profile-fields">
          <label>한 줄 소개 <input v-model="draft.headline" required maxlength="120"></label>
          <label>개발 분야 <input v-model="draft.field" required maxlength="40" placeholder="예: 웹 개발"></label>
          <label>자기소개 <textarea v-model="draft.bio" maxlength="4000" rows="4"></textarea></label>

          <div class="profile-fields">
            <label>사용 기술 검색 <input v-model="skillQuery" maxlength="100" @keydown.enter.prevent="findSkills"></label>
            <button class="button" type="button" :disabled="searching" @click="findSkills">기술 검색</button>
            <p v-if="skillError" role="alert" class="account-error">{{ skillError }}</p>
            <p v-if="skillResults?.length === 0" role="status">검색 결과가 없어요.</p>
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

          <section class="privacy-fields" aria-labelledby="profile-settings">
          <h3 id="profile-settings">공개와 추천 설정</h3>
          <details>
            <summary>프로필 공개 및 AI 추천 안내</summary>
            <p>{{ policy.publicNotice }}</p>
            <p>{{ policy.recommendationNotice }}</p>
          </details>
          <p class="profile-note">기술과 경험은 나중에 추가할 수 있어요. 추천 근거에는 저장한 작업 경험이 사용돼요. 다른 회원의 프로필 조회에는 공개와 AI 추천 참여 설정이 모두 켜져 있어야 해요.</p>
          <p class="muted" v-if="demo">공개와 추천 참여를 모두 선택하면 받은 후기와 태그도 다른 로그인 회원에게 보여요.</p>
          <label class="account-check"><input v-model="draft.isPublic" type="checkbox"> 프로필 공개</label>
          <label class="account-check"><input v-model="draft.matchingOptIn" type="checkbox"> AI 추천 참여</label>
          <label class="account-check"><input v-model="draft.availableForNewWork" type="checkbox"> 새 작업 가능</label>
          </section>
          <p v-if="editorOpen" class="profile-note">작업 경험 편집을 마친 뒤 프로필을 저장할 수 있어요.</p>
          <button class="button primary" type="submit" :disabled="editorOpen">{{ busy ? '저장 중…' : '프로필 저장' }}</button>
          <p v-if="error && !editorOpen && !deleteId" class="account-error">{{ error }}</p>
        </fieldset>
      </form>

      <section class="account-panel" aria-labelledby="experience-title">
        <header class="experience-heading">
          <h2 id="experience-title">작업 프로젝트</h2>
          <button v-if="profile && !editorOpen" type="button" :disabled="busy || stale"
            @click="editExperience(null)">프로젝트 추가</button>
        </header>
        <p v-if="!profile" class="profile-note">프로필 기본 정보를 저장하면 작업 경험을 추가할 수 있어요.</p>
        <template v-else>
          <p v-if="!profile.experiences.length && !editorOpen" class="profile-note">등록한 프로젝트가 없어요.</p>
          <div v-if="profile.experiences.length" class="gallery-grid">
            <ExperienceCard v-for="item in profile.experiences" :key="item.experienceId" :experience="item">
              <template #actions>
                <button class="button" type="button" :disabled="busy || stale || editorOpen"
                        @click="editExperience(item)">수정</button>
                <button class="button" type="button" :disabled="busy || stale || editorOpen || deleteId === item.experienceId"
                        @click="deleteId = item.experienceId">삭제</button>
                <div v-if="deleteId === item.experienceId" class="profile-actions">
                  <span>{{ item.title }}을(를) 삭제할까요?</span>
                  <button class="button" type="button" :disabled="busy || stale" @click="removeExperience(item)">삭제 확인</button>
                  <button class="button" type="button" :disabled="busy" @click="deleteId = null">취소</button>
                </div>
              </template>
            </ExperienceCard>
          </div>
          <form v-if="editorOpen" class="experience-editor" @submit.prevent="submitExperience">
            <h3>{{ editing ? '프로젝트 수정' : '프로젝트 추가' }}</h3>
            <fieldset :disabled="busy || stale" class="profile-fields">
              <label>프로젝트명 <input v-model="experience.title" required maxlength="160"></label>
              <label>담당 역할 <input v-model="experience.roleName" required maxlength="120"></label>
              <label>구현 내용 <textarea v-model="experience.summary" required maxlength="4000" rows="4"></textarea></label>
              <label>시작 월 <input v-model="experience.startMonth" type="month"></label>
              <label v-if="!experience.ongoing">종료 월 <input v-model="experience.endMonth" type="month"></label>
              <label class="account-check"><input v-model="experience.ongoing" type="checkbox"> 진행 중</label>
              <label>포트폴리오 링크 <input v-model="experience.portfolioUrl" type="url" maxlength="1000"></label>
              <div class="profile-actions">
                <button class="button primary" type="submit">프로젝트 저장</button>
                <button class="button" type="button" @click="editorOpen = false">취소</button>
              </div>
            </fieldset>
          </form>
          <p v-if="error && (editorOpen || deleteId)" class="account-error">{{ error }}</p>
        </template>
      </section>
    </template>
  </div>
</template>

<style scoped>
.profile-page { overflow-wrap: anywhere; }
.profile-page > form { width: min(100%, 760px); }
.profile-page h2, .profile-page h3, .profile-page p { margin: 0; }
.profile-page > p, .profile-page > button { margin-bottom: 1rem; }
.profile-fields { display: grid; gap: .8rem; border: 0; padding: 0; margin: 0; min-width: 0; }
.profile-fields textarea { resize: vertical; min-height: 6rem; padding: .65rem; font: inherit;
  border: 1px solid var(--border); border-radius: .5rem; }
.profile-actions, .skill-list { display: flex; gap: .55rem; flex-wrap: wrap; align-items: center; }
.skill-list { padding: 0; margin: 0; list-style: none; }
.experience-heading { display: flex; align-items: center; flex-wrap: wrap; justify-content: space-between; gap: .75rem; }
.experience-editor { display: grid; gap: .55rem; width: min(100%, 720px); padding: .85rem 0; border-top: 1px solid var(--border); }
.profile-note { color: var(--muted); }
details p { padding-top: .55rem; }
.profile-base > fieldset { grid-template-columns:1.15fr 1fr; column-gap:32px; }
.profile-base > fieldset > * { grid-column:1; }
.profile-base > fieldset > .privacy-fields { grid-column:2; grid-row:1/6; align-self:start; display:grid; gap:13px; padding:19px; background:#f3f7ff; border-radius:11px; border:1px solid #dae5fa; }
.privacy-fields h3 { font-size:17px; }
.profile-note { font-size:14px; }
.profile-base .profile-fields .profile-fields { grid-template-columns:minmax(0,1fr) auto; align-items:end; }
.profile-base .profile-fields .profile-fields :is(ul,p) { grid-column:1/-1; }
@media(max-width:800px){
  .profile-base > fieldset { grid-template-columns:1fr; }
  .profile-base > fieldset > .privacy-fields { grid-area:auto; }
}
</style>

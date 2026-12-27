<script setup lang="ts">
import { displayText } from "./display-label"
import SaveNotice from './SaveNotice.vue'
import { skillSearchTerm } from './skill-search'
import HelpTip from './HelpTip.vue'
import { computed, inject, onMounted, ref, watch } from 'vue'
import PublicFeedback from './PublicFeedback.vue'
import ExperienceCard from './ExperienceCard.vue'
import ProfileExperienceFields from './ProfileExperienceFields.vue'
import { useAuthStore } from './auth-store'
import { useRouter } from 'vue-router'
import {
  ApiError, deleteExperience, myProfile, profilePolicy, saveExperience, saveProfile, searchSkills,
} from './change-api'
import type { DeveloperProfile, Experience, Skill } from './change-api'

const info = ref<HTMLDialogElement>()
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
const visibleBio = computed({ get: () => displayText(draft.value.bio), set: (value: string) => { draft.value.bio = value } })
const loading = ref(true)
const busy = ref(false)
const stale = ref(false)
const message = ref('')
const error = ref('')
const profileChanged = computed(() => JSON.stringify(draft.value) !== JSON.stringify(profileFields(profile.value)))

const saveNotice = ref(false)
const skillFocused = ref(false)
const activeSkill = ref(0)
const skillQuery = ref('')
const skillResults = ref<Skill[] | null>(null)
const searching = ref(false)
const skillError = ref('')
const skillMessage = ref('')
const blankExperience = () => ({
  title: '', roleName: '', summary: '', startMonth: '', endMonth: '', ongoing: false, portfolioUrl: '',
})
const experience = ref(blankExperience())
const editing = ref<Experience | null>(null)
const editorOpen = ref(false)
const hasExperience = computed(() => !!profile.value?.experiences.length)
const firstProject = computed(() => !hasExperience.value && (draft.value.isPublic || editorOpen.value))
const skillInput = ref<HTMLInputElement>()
watch(() => draft.value.isPublic, enabled => {
  // Keep a partially written project visible when someone unchecks public.
  if (!enabled && !hasExperience.value && Object.values(experience.value).some(Boolean)) editorOpen.value = true
})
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
  stale.value ||= ['STALE_REVISION', 'POLICY_CHANGED', 'IDEMPOTENCY_EXPIRED'].includes(failure?.code ?? '')
  error.value = stale.value ? '프로필이나 안내 내용이 바뀌었어요. 다시 불러와 주세요.' : ({
    ACTION_NOT_ALLOWED: '일반 회원으로 로그인하면 프로필을 관리할 수 있어요.',
    VALIDATION_FAILED: '입력한 내용을 확인해 주세요. 포트폴리오 주소는 http 또는 https로 시작해야 해요.',
    NEW_TRADE_NOT_ALLOWED: '지금은 추천에 참여하거나 새 작업을 받을 수 없어요.',
    PROFILE_INCOMPLETE: '프로필을 공개하려면 기술을 선택하고 프로젝트를 입력해 주세요.',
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
    experience.value = blankExperience()
    editing.value = null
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

const retrySearch = ref(0)
watch([() => skillQuery.value.trim(), retrySearch, skillFocused], ([term], _, onCleanup) => {
  activeSkill.value = 0
  skillResults.value = null
  skillError.value = ''
  searching.value = true
  if (!term && !skillFocused.value) { searching.value = false; return }
  let current = true
  const timer = setTimeout(async () => {
    try {
      const results = await searchSkills(skillSearchTerm(term))
      if (current) skillResults.value = results.items
    } catch (cause) {
      if (!current) return
      if (cause instanceof ApiError && cause.status === 401) await report(cause)
      else skillError.value = '기술 목록을 불러오지 못했어요.'
    } finally {
      if (current) searching.value = false
    }
  }, 220)
  onCleanup(() => { current = false; clearTimeout(timer) })
})

async function addSingleMatch(event: KeyboardEvent) {
  if (event.isComposing) return
  const query = skillQuery.value
  if (!skillResults.value) {
    try {
      const result = await searchSkills(skillSearchTerm(query))
      if (skillQuery.value !== query) return
      skillResults.value = result.items
    } catch { skillError.value = '기술 목록을 불러오지 못했어요.'; return }
  }
  const matches = skillResults.value?.filter(skill => !selected(skill.skillId))
  const exact = matches?.find(skill => skill.name.toLowerCase() === skillSearchTerm(skillQuery.value).toLowerCase())
  if (exact) selectSkill(exact)
  else if (matches?.length) selectSkill(matches[Math.min(activeSkill.value, matches.length - 1)])
}

function selected(id: string) {
  return draft.value.skills.some(skill => skill.skillId === id)
}

function selectSkill(skill: Skill) {
  if (selected(skill.skillId) || draft.value.skills.length >= 50) return
  draft.value.skills.push(skill)
  if (error.value === missingSkill) error.value = ''
  skillQuery.value = ''
  skillMessage.value = skill.name + ' 기술을 추가했어요. 프로필 저장을 누르면 반영돼요.'
}

function projectPayload(expectedVersion: number) {
  const entry = experience.value
  if (!entry.title.trim() || !entry.roleName.trim() || !entry.summary.trim()) {
    error.value = '프로젝트명, 담당 역할, 구현 내용을 모두 입력해 주세요.'
    return
  }
  if (!entry.ongoing && entry.startMonth && entry.endMonth && entry.endMonth < entry.startMonth) {
    error.value = '종료 월이 시작 월보다 빨라요.'
    return
  }
  return {
    title: entry.title.trim(), roleName: entry.roleName.trim(), summary: entry.summary.trim(),
    startMonth: entry.startMonth || null, endMonth: entry.ongoing ? null : entry.endMonth || null,
    ongoing: entry.ongoing, portfolioUrl: entry.portfolioUrl.trim() || null, expectedVersion,
  }
}

const missingSkill = '프로필을 공개하려면 사용 기술을 하나 이상 선택해 주세요.'
function submitProfile() {
  const version = policy.value?.version
  if (!version || (hasExperience.value && editorOpen.value)) return
  if (draft.value.isPublic && !draft.value.skills.length) {
    error.value = missingSkill
    skillInput.value?.focus()
    return
  }
  const expectedRowVersion = profile.value?.rowVersion ?? 0
  const firstExperience = firstProject.value ? projectPayload(expectedRowVersion) : undefined
  if (firstProject.value && !firstExperience) return
  return run(async () => {
    const { headline, bio, field, skills, ...settings } = draft.value
    const payload = {
      headline: headline.trim(), bio: bio.trim(), field: field.trim(), ...settings,
      skills: skills.map(({ skillId }) => ({ skillId })), expectedRowVersion,
      ...(firstExperience && { firstExperience }),
      consentVersion: version,
    }
    const saved = await saveProfile(payload, requestKey('profile', payload))
    profile.value = saved
    draft.value = profileFields(saved)
    editorOpen.value = false
    experience.value = blankExperience()
    message.value = firstExperience ? '프로필과 첫 프로젝트를 함께 저장했어요.' : '프로필을 저장했어요.'
    saveNotice.value = true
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
  if (stale.value) error.value = '다른 곳에서 프로필을 수정했어요. 다시 불러와 주세요.'
}

function submitExperience() {
  const current = profile.value
  if (!current) return
  const payload = projectPayload(editing.value?.rowVersion ?? current.rowVersion)
  if (!payload) return
  return run(async () => {
    const id = editing.value?.experienceId ?? null
    const saved = await saveExperience(id, payload, requestKey('experience:' + (id ?? 'new'), payload))
    applyExperiences(id ? current.experiences.map(item => item.experienceId === id ? saved.experience : item)
      : [...current.experiences, saved.experience], saved.profileRowVersion)
    editorOpen.value = false
    message.value = '작업 경험을 저장했어요.'
    saveNotice.value = true
  })
}

function removeExperience(item: Experience) {
  const current = profile.value
  if (!current) return
  if (current.isPublic && current.experiences.length === 1) {
    error.value = '마지막 작업 경험을 지우려면 먼저 프로필을 비공개로 바꿔 주세요.'
    return
  }
  return run(async () => {
    const result = await deleteExperience(item.experienceId, item.rowVersion,
      requestKey('delete:' + item.experienceId, item.rowVersion))
    applyExperiences(current.experiences.filter(entry => entry.experienceId !== item.experienceId), result.profileRowVersion)
    experience.value = blankExperience()
    editing.value = null
    deleteId.value = null
    message.value = '작업 경험을 삭제했어요.'
  })
}
</script>

<template>
  <SaveNotice v-model="saveNotice" />
  <div class="profile-page">
    <header class="page-head">
      <h1>개발자 프로필</h1>
      <RouterLink v-if="profile && auth.member" class="button-link"
        :to="{ name: 'developer-portfolio', params: { memberId: auth.member.memberId } }">프로필 미리보기</RouterLink>
    </header>
    <p v-if="loading" role="status">프로필을 불러오고 있어요.</p>
    <p v-if="message" role="status">{{ message }}</p>
    <p v-if="error" class="account-error" role="alert">{{ error }}</p>
    <button v-if="!loading && (stale || !policy)" class="button" type="button" @click="load">
      {{ profileChanged && stale ? '수정한 내용 버리고 다시 불러오기' : '다시 불러오기' }}
    </button>

    <template v-if="!loading && policy">
      <form class="account-panel" @submit.prevent="submitProfile">
        <h2>기본 정보</h2>
        <fieldset :disabled="busy || stale" class="profile-fields">
          <label>한 줄 소개 <input v-model="draft.headline" required maxlength="120"></label>
          <label>개발 분야 <input v-model="draft.field" required maxlength="40" placeholder="예: 웹 개발"></label>
          <label>자기소개 <textarea v-model="visibleBio" maxlength="4000" rows="4"></textarea></label>

          <div class="profile-fields">
            <label>사용 기술 검색
              <input v-model="skillQuery" type="search" @focus="skillFocused = true" @keydown.down.prevent="activeSkill = Math.min(activeSkill + 1, (skillResults?.filter(row => !selected(row.skillId)).length ?? 1) - 1)" @keydown.up.prevent="activeSkill = Math.max(0, activeSkill - 1)" maxlength="100" placeholder="기술 이름을 입력하세요. 예) Java, MySQL"
                ref="skillInput" :aria-describedby="draft.isPublic && !draft.skills.length ? 'required-skill' : undefined"
                @keydown.enter.prevent="addSingleMatch">
            </label>
            <p v-if="draft.isPublic && !draft.skills.length" id="required-skill" class="profile-note">{{ missingSkill }}</p>
            <div v-if="skillFocused || skillQuery.trim() || draft.skills.length >= 50" aria-live="polite">
              <p v-if="skillError" class="account-error">{{ skillError }} <button type="button" @click="retrySearch++">다시 검색</button></p>
              <p v-else-if="searching" class="muted">검색 중…</p>
              <p v-else-if="skillResults?.length === 0">검색 결과가 없어요.</p>
              <p v-else-if="skillResults?.every(row => selected(row.skillId))" class="muted">이미 추가한 기술이에요.</p>
              <ul v-else-if="skillResults" class="skill-list" aria-label="기술 검색 결과">
                <li v-for="(skill, index) in skillResults.filter(row => !selected(row.skillId))" :key="skill.skillId">
                  <button v-if="draft.skills.length < 50" type="button" @click="selectSkill(skill)" :class="{ primary: index === activeSkill }">+ {{ skill.name }} 추가</button>
                </li>
              </ul>
              <p v-if="draft.skills.length >= 50">기술은 최대 50개까지 등록할 수 있어요.</p>
            </div>
            <p v-if="skillMessage" role="status">{{ skillMessage }}</p>
            <ul v-if="draft.skills.length" class="skill-list picked" aria-label="선택한 기술">
              <li v-for="skill in draft.skills" :key="skill.skillId">
                <button type="button" :aria-label="skill.name + ' 제거'"
                  @click="draft.skills = draft.skills.filter(item => item.skillId !== skill.skillId)">{{ skill.name }} <span aria-hidden="true">×</span></button>
              </li>
            </ul>
          </div>

          <div class="visibility-title">
            <h3><HelpTip class="profile-tip" label="공개 범위"><template #anchor>공개 설정</template>프로필 공개와 AI 추천 참여를 모두 켜면 다른 회원이 {{ demo ? '프로필과 공개 후기를' : '프로필을' }} 볼 수 있어요.</HelpTip></h3>
            <button type="button" class="policy-link" @click="info?.showModal()">이용 안내</button>
          </div>
          <dialog class="modal" ref="info" aria-label="프로필 이용 안내">
            <div class="fields">
              <h3>프로필 공개</h3><p>{{ policy.publicNotice }}</p>
              <h3>AI 추천 참여</h3><p>{{ policy.recommendationNotice }}</p>
              <button type="button" @click="info?.close()">닫기</button>
            </div>
          </dialog>
          <div class="privacy-options">
          <label class="account-check"><input v-model="draft.isPublic" type="checkbox"> 프로필 공개</label>
          <label class="account-check"><input v-model="draft.matchingOptIn" type="checkbox"> AI 추천 참여</label>
          <label class="account-check"><input v-model="draft.availableForNewWork" type="checkbox"> 새 작업 가능</label>
          </div>
          <template v-if="!hasExperience">
            <div class="experience-heading">
              <h3>작업 경험</h3>
              <button v-if="!firstProject" type="button" @click="editExperience(null)">프로젝트 추가</button>
              <button v-else-if="!draft.isPublic" type="button"
                @click="editorOpen = false; experience = blankExperience(); error = ''">프로젝트 입력 취소</button>
            </div>
            <template v-if="firstProject">
              <p class="profile-note">프로젝트명, 담당 역할, 구현 내용을 입력해 주세요. 프로필을 저장하면 첫 프로젝트도 함께 등록돼요.</p>
              <ProfileExperienceFields v-model="experience" />
            </template>
            <p v-else class="profile-note">공개하려면 사용 기술과 프로젝트가 하나 이상 필요해요.</p>
          </template>
          <p v-else-if="editorOpen" class="profile-note">작업 경험을 먼저 저장하거나 취소하세요.</p>
          <button class="button primary" type="submit" :disabled="hasExperience && editorOpen">프로필 저장</button>
          <p v-if="error && (!hasExperience || !editorOpen) && !deleteId" class="account-error">{{ error }}</p>
        </fieldset>
      </form>

      <section v-if="profile && hasExperience" class="account-panel" aria-labelledby="experience-title">
        <header class="experience-heading">
          <h2 id="experience-title">작업 경험</h2>
          <button v-if="!editorOpen" type="button" :disabled="busy || stale"
            @click="editExperience(null)">프로젝트 추가</button>
        </header>
          <div class="gallery-grid">
            <ExperienceCard v-for="item in profile.experiences" :key="item.experienceId" :experience="item">
              <template #actions>
                <button class="button" type="button" :disabled="busy || stale || editorOpen"
                        @click="editExperience(item)">수정</button>
                <button class="button" type="button" :disabled="busy || stale || editorOpen || deleteId === item.experienceId"
                        @click="deleteId = item.experienceId">삭제</button>
                <div v-if="deleteId === item.experienceId" class="profile-actions">
                  <span>{{ displayText(item.title) }}을(를) 삭제할까요?</span>
                  <button class="button" type="button" :disabled="busy || stale" @click="removeExperience(item)">삭제 확인</button>
                  <button class="button" type="button" :disabled="busy" @click="deleteId = null">취소</button>
                </div>
              </template>
            </ExperienceCard>
          </div>
          <form v-if="editorOpen" class="experience-editor" @submit.prevent="submitExperience">
            <h3>{{ editing ? '프로젝트 수정' : '프로젝트 추가' }}</h3>
            <fieldset :disabled="busy || stale" class="profile-fields">
              <ProfileExperienceFields v-model="experience" />
              <div class="profile-actions">
                <button class="button primary" type="submit">프로젝트 저장</button>
                <button class="button" type="button" @click="editorOpen = false">취소</button>
              </div>
            </fieldset>
          </form>
          <p v-if="error && (editorOpen || deleteId)" class="account-error">{{ error }}</p>
      </section>
      <PublicFeedback v-if="profile?.isPublic && profile.matchingOptIn && auth.member"
        :key="auth.member.memberId + ':' + profile.rowVersion" :member="auth.member.memberId" label="공개 후기" inline />
    </template>
  </div>
</template>

<style scoped>
.profile-page { overflow-wrap: anywhere; }
.profile-page { max-width:880px; margin-inline:auto; }
.team-app .profile-page > :is(form,section,.profile-feedback) { width:100%; max-width:none; margin-inline:0; }
.profile-page .profile-fields { gap:16px; }
.profile-page .profile-fields h3 { margin-top:14px; font-size:18px; }
.profile-page :is(.profile-note,small) { font-size:14px; color:var(--muted); line-height:1.6; }
.profile-page h2, .profile-page h3, .profile-page p { margin: 0; }
.profile-page > p, .profile-page > button { margin-bottom: 1rem; }
.profile-fields { display: grid; gap: .8rem; border: 0; padding: 0; margin: 0; min-width: 0; }
.profile-fields textarea { resize: vertical; min-height: 6rem; padding: .65rem; font: inherit;
  border: 1px solid var(--border); border-radius: .5rem; }
.profile-actions, .skill-list { display: flex; gap: .55rem; flex-wrap: wrap; align-items: center; }
.skill-list button { min-height: 34px; border-radius: 18px; padding: 6px 12px; }
.picked button { background: var(--soft); border-color: var(--border); }
.skill-list { padding: 0; margin: 0; list-style: none; }
.experience-heading { display: flex; align-items: center; flex-wrap: wrap; justify-content: space-between; gap: .75rem; }
.experience-editor { display: grid; gap: .55rem; width: min(100%, 720px); padding: .85rem 0; border-top: 1px solid var(--border); }
.profile-note { color: var(--muted); }
details p { padding-top: .55rem; }
</style>
<style scoped>
.visibility-title { margin-top:12px; padding-top:18px; border-top:1px solid var(--border); display:flex; align-items:center; justify-content:space-between }
.privacy-options { display:grid; grid-template-columns:repeat(auto-fit,minmax(min(170px,100%),1fr)); gap:12px; }
.team-app .privacy-options .account-check { padding:16px; border-radius:12px; border:1px solid var(--border); margin:0; font-weight:650; cursor:pointer; }
</style>

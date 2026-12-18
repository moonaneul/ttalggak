import { computed, onMounted, onUnmounted, ref } from 'vue'
import { profilePublicationIssue } from './access'
import { notifyProfileChange } from './recommendations/profileUpdates'
import { useAuthStore } from './auth-store'
import { onBeforeRouteLeave, useRouter } from 'vue-router'
import {
  ApiError, deleteExperience, myProfile, profilePolicy, saveExperience, saveProfile, searchSkills,
} from './change-api'
import type { DeveloperProfile, Experience, Skill } from './change-api'

export function useProfileEditor() {
  const router = useRouter()
  const auth = useAuthStore()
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
      if (auth.sessionExpired) await router.replace({ name: 'login', query: { next: '/profile' } })
      return
    }
    if (failure?.status === 503) {
      error.value = '서버 응답이 늦어 처리 결과를 확인하지 못했어요. 입력한 내용은 이 화면에 남아 있어요. 잠시 후 다시 시도해 주세요.'
      return
    }
    stale.value ||= ['STALE_REVISION', 'POLICY_CHANGED', 'IDEMPOTENCY_EXPIRED'].includes(failure?.code ?? '')
    error.value = stale.value ? '프로필이나 안내가 바뀌었어요. 최신 정보를 다시 불러와 주세요.' : ({
      ACTION_NOT_ALLOWED: '일반 회원으로 로그인하면 프로필을 관리할 수 있어요.',
      VALIDATION_FAILED: editorOpen.value
        ? '프로젝트명, 담당 역할과 구현 내용을 확인해 주세요. 포트폴리오 링크는 http 또는 https로 시작해야 해요.'
        : '한 줄 소개와 개발 분야를 입력하고 선택한 기술을 확인해 주세요.',
      NEW_TRADE_NOT_ALLOWED: '현재 계정으로는 AI 추천 참여와 새 작업 가능을 켤 수 없어요. 두 설정을 끄고 다시 저장해 주세요.',
      RESOURCE_NOT_FOUND: '선택한 작업 경험을 찾을 수 없어요. 프로필을 다시 불러와 주세요.',
      CSRF_INVALID: '요청을 확인하지 못했어요. 다시 시도해 주세요.',
    } as Record<string, string>)[failure?.code ?? ''] ?? '요청을 완료하지 못했어요. 다시 시도해 주세요.'
  }

  const originalExperience = ref('')
  const projectChanged = computed(() => editorOpen.value && originalExperience.value !== JSON.stringify(experience.value))
  const dirty = computed(() => projectChanged.value || profileChanged.value)
  const changeSummary = ref<string[]>([])
  function beforeUnload(event: BeforeUnloadEvent) {
    if (dirty.value || busy.value) { event.preventDefault(); event.returnValue = true }
  }
  onMounted(() => window.addEventListener('beforeunload', beforeUnload))
  onUnmounted(() => window.removeEventListener('beforeunload', beforeUnload))
  onBeforeRouteLeave(to => {
    if (!auth.member || to.name === 'login') return true
    if (busy.value) { error.value = '저장이 끝나면 이동해 주세요.'; return false }
    return !dirty.value || window.confirm('저장하지 않은 프로필이나 프로젝트 내용이 있어요. 편집을 중단하고 이동할까요?')
  })
  function cancelEdit() {
    if (!projectChanged.value || window.confirm('프로젝트에 입력한 내용을 지울까요?')) {
      editorOpen.value = false
      error.value = ''
    }
  }

  // On a version conflict, merge only changed input fields into the latest record.
  // Consent always comes from the server and must be reviewed again.
  async function load(keep = false) {
    if (busy.value) return
    loading.value = true
    message.value = error.value = ''
    try {
      const [saved, notices] = await Promise.all([myProfile(), profilePolicy()])
      const next = profileFields(saved)
      changeSummary.value = []
      if (keep) {
        const before = profileFields(profile.value)
        for (const k of ['headline','field','bio'] as const) {
          if (draft.value[k] === before[k]) continue
          if (next[k] !== before[k] && next[k] !== draft.value[k]) {
            changeSummary.value.push(({headline:'한 줄 소개', field:'개발 분야', bio:'자기소개'})[k] + ' (현재 저장값) ' + next[k])
          }
          next[k] = draft.value[k]
        }
        if (JSON.stringify(before.skills) !== JSON.stringify(draft.value.skills)) {
          changeSummary.value.push('현재 저장된 기술 ' + (next.skills.map(s => s.name).join(', ') || '없음'))
          next.skills = draft.value.skills
        }
        if (editorOpen.value && editing.value) {
          const latest = saved?.experiences.find(e => e.experienceId === editing.value?.experienceId)
          changeSummary.value.push(latest ? '등록된 프로젝트와 입력 내용을 비교한 뒤 저장해 주세요.' : '삭제된 프로젝트예요. 저장하면 새로 등록돼요.')
          editing.value = latest ?? null
        }
        message.value = '작성한 내용과 최신 정보를 불러왔어요. 공개와 추천 설정은 서버에 저장된 값이니 다시 확인해 주세요.'
      } else editorOpen.value = false
      profile.value = saved
      draft.value = next
      policy.value = notices
      stale.value = false
      deleteId.value = null
      attempt = null
    } catch (cause) {
      await report(cause)
    } finally {
      loading.value = false
    }
  }
  onMounted(() => load())

  async function run(operation: () => Promise<void>) {
    if (busy.value || stale.value) return
    message.value = error.value = ''
    busy.value = true
    try {
      await operation()
      changeSummary.value = []
      notifyProfileChange()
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

  const publicationIssue = computed(() =>
    profilePublicationIssue(draft.value.isPublic, draft.value.skills, profile.value?.experiences))

  function submitProfile() {
    const version = policy.value?.version
    if (!version || editorOpen.value || publicationIssue.value) return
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
    message.value = error.value = ''
    editing.value = existing
    experience.value = existing ? {
      title: existing.title, roleName: existing.roleName, summary: existing.summary,
      startMonth: existing.startMonth ?? '', endMonth: existing.endMonth ?? '',
      ongoing: existing.ongoing, portfolioUrl: existing.portfolioUrl ?? '',
    } : blankExperience()
    deleteId.value = null
    originalExperience.value = JSON.stringify(experience.value)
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
    message.value = ''
    const missing = !entry.title.trim() ? '프로젝트명' : !entry.roleName.trim() ? '담당 역할'
      : !entry.summary.trim() ? '구현 내용' : ''
    if (missing) { error.value = missing + ' 항목을 입력해 주세요.'; return }
    const link = entry.portfolioUrl.trim()
    if (link) {
      try {
        const uri = new URL(link)
        if (!/^https?:\/\/[^\s/\\]/iu.test(link) || /[\s\\]/u.test(link)
            || uri.username || uri.password || uri.port === '0') throw new Error()
      } catch {
        error.value = '포트폴리오 링크는 로그인 정보 없이 http:// 또는 https://로 시작하는 올바른 주소를 입력해 주세요.'
        return
      }
    }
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
      message.value = ''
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

  return {
    publicationIssue, auth, profile, policy, draft, loading, busy, stale, message, error, profileChanged, dirty, changeSummary, load,
    skillQuery, skillResults, skillError, selected, selectSkill, searching, findSkills, submitProfile,
    experience, editing, editorOpen, deleteId, editExperience, submitExperience, removeExperience, cancelEdit,
  }
}

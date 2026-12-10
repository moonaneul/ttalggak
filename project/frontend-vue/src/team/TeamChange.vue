<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import {
  ApiError, currentAgreement, currentMember, currentProject, getPolicy, login, projectList,
  readAnalysis, registerRequest, startAnalysis,
} from './change-api'
import type { Agreement, ChangeRequest, Job, Policy, Project } from './change-api'
import ReviewPanel from './ReviewPanel.vue'
import SocialSignup from './SocialSignup.vue'

const member = ref('')
const loginId = ref('')
const password = ref('')
const projects = ref<Project[]>([])
const cursor = ref<string | null>(null)
const selectedId = ref('')
const agreement = ref<Agreement | null>(null)
const description = ref('')
const consent = ref(false)
const policy = ref<Policy | null>(null)
const request = ref<ChangeRequest | null>(null)
const job = ref<Job | null>(null)
const busy = ref(false)
const error = ref('')
const pending = new AbortController()
let registerAttempt: { body: string; key: string } | null = null
let analysisKey: string | null = null

const selected = computed(() => projects.value.find(project => project.workspaceId === selectedId.value))
const canRequest = computed(() => selected.value?.mySide === 'CLIENT' && !selected.value.archived && !!agreement.value)
const labels = {
  IN_SCOPE_CORRECTION_CANDIDATE: '기존 범위 보완 후보',
  CONTRACT_CHANGE_CANDIDATE: '계약 변경 후보',
  NEEDS_CLARIFICATION: '추가 확인 필요',
}
const citations = computed(() => {
  const basis = agreement.value
  if (!basis) return []
  const prefix = 'agreement-' + basis.revisionId
  return (job.value?.result?.source_ids ?? []).map(id => {
    const item = basis.contract.items.find(item => id === prefix + '-requirement-' + item.requirementId)
    const criterion = basis.contract.criteria.find(criterion => id === prefix + '-criterion-' + criterion.id)
    return { id, text: item?.description ?? criterion?.expectedResult ?? id }
  })
})

async function act(operation: () => Promise<void>) {
  busy.value = true
  error.value = ''
  try {
    await operation()
  } catch (cause) {
    const code = cause instanceof ApiError ? cause.code : ''
    if (!pending.signal.aborted) {
      error.value = ({
        STALE_REVISION: '계약이나 요청이 갱신되었습니다. 프로젝트를 다시 선택해 주세요.',
        POLICY_CHANGED: 'AI 이용 안내가 변경되었습니다. 프로젝트를 다시 선택해 주세요.',
        RESOURCE_NOT_FOUND: '현재 계정에서 접근할 수 있는 확정 계약을 확인해 주세요.',
      } as Record<string, string>)[code] ?? '요청을 완료하지 못했습니다. 연결과 권한을 확인해 주세요.'
    }
  } finally {
    busy.value = false
  }
}

async function loadProjects(append = false) {
  const page = await projectList(append ? cursor.value ?? undefined : undefined)
  projects.value = append ? [...projects.value, ...page.items] : page.items
  cursor.value = page.nextCursor
}

onMounted(async () => {
  try {
    member.value = (await currentMember()).nickname
  } catch (cause) {
    if (!(cause instanceof ApiError && [401, 403].includes(cause.status))) {
      error.value = 'Java 서버에 연결할 수 없습니다.'
    }
    return
  }
  await act(loadProjects)
})
onUnmounted(() => pending.abort())

function signIn() {
  return act(async () => {
    try { member.value = (await login(loginId.value, password.value)).nickname }
    finally { password.value = '' }
    await loadProjects()
  })
}

function openProject() {
  agreement.value = null
  policy.value = null
  job.value = null
  request.value = null
  consent.value = false
  description.value = ''
  registerAttempt = null
  analysisKey = null
  if (!selectedId.value) return
  return act(async () => {
    const [basis, terms] = await Promise.all([currentAgreement(selectedId.value), getPolicy()])
    agreement.value = basis
    policy.value = terms
  })
}

function register() {
  return act(async () => {
    const basis = await currentAgreement(selectedId.value)
    const workspace = await currentProject(selectedId.value)
    if (basis.snapshotHash !== agreement.value?.snapshotHash) throw new ApiError(409, 'STALE_REVISION')
    const body = JSON.stringify([basis.revisionId, workspace.stateEpoch, description.value.trim()])
    if (registerAttempt?.body !== body) registerAttempt = { body, key: crypto.randomUUID() }
    request.value = await registerRequest(selectedId.value, basis.revisionId, workspace.stateEpoch,
      description.value.trim(), registerAttempt.key)
  })
}

function analyze() {
  return act(async () => {
    if (!consent.value || !request.value || !policy.value) return
    if (job.value?.status === 'FAILED') analysisKey = null
    analysisKey ??= crypto.randomUUID()
    job.value = await startAnalysis(request.value, policy.value.version, analysisKey)
    const runId = job.value.aiRunId
    for (let attempt = 0; attempt < 44 && !pending.signal.aborted; attempt++) {
      const latest = await readAnalysis(runId, pending.signal)
      if (latest.status === 'SUCCEEDED') {
        const current = await currentAgreement(selectedId.value)
        if (current.snapshotHash !== agreement.value?.snapshotHash) throw new ApiError(409, 'STALE_REVISION')
      }
      job.value = latest
      if (latest.status !== 'PENDING' && latest.status !== 'RUNNING') return
      await new Promise(resolve => setTimeout(resolve, 800))
    }
    if (!pending.signal.aborted) error.value = '아직 처리 중입니다. 다시 조회할 수 있습니다.'
  })
}
</script>

<template>
  <main class="team-change">
    <header><a href="/demo/">딸깍</a><span v-if="member">{{ member }}</span></header>
    <h1>계약 변경 비교</h1>
    <p v-if="error" role="alert" class="error">{{ error }}</p>

    <template v-if="!member">
      <form class="panel fields" @submit.prevent="signIn">
        <label>아이디<input v-model="loginId" required autocomplete="username"></label>
        <label>비밀번호<input v-model="password" type="password" required autocomplete="current-password"></label>
        <button :disabled="busy" type="submit">로그인</button>
      </form>
      <SocialSignup @signed-in="name => { member = name; act(loadProjects) }" />
    </template>
    <template v-else>
      <div class="panel fields">
        <label>내 프로젝트
          <select v-model="selectedId" :disabled="busy" @change="openProject">
            <option value="">프로젝트 선택</option>
            <option v-for="project in projects" :key="project.workspaceId"
                    :value="project.workspaceId" :disabled="!project.currentRevisionId">{{ project.title }}</option>
          </select>
        </label>
        <button v-if="cursor" type="button" :disabled="busy" @click="act(() => loadProjects(true))">프로젝트 더 보기</button>
      </div>
      <div v-if="agreement" class="columns">
        <section class="panel fields">
          <h2>현행 계약 v{{ agreement.versionNo }}</h2>
          <p>계약 리비전 {{ agreement.revisionId }}</p>
          <ul><li v-for="item in agreement.contract.items" :key="item.requirementId"><strong>{{ item.name }}</strong> {{ item.description }}</li></ul>
        </section>
        <section class="panel fields">
          <h2>변경 요청</h2>
          <form v-if="canRequest && !request" class="fields" @submit.prevent="register">
            <label>요청 내용<textarea v-model="description" required maxlength="4000" rows="4"></textarea></label>
            <button type="submit" :disabled="busy || !description.trim()">변경 요청 등록</button>
          </form>
          <p v-else-if="!canRequest">읽기 전용 프로젝트입니다.</p>
          <template v-else-if="request">
            <p>{{ description }}</p>
            <p>요청 #{{ request.workRequestId }}</p>
            <details v-if="policy"><summary>AI 이용 안내</summary><p>{{ policy.content }}</p></details>
            <label class="inline"><input v-model="consent" type="checkbox" :disabled="busy"> 이 요청의 AI 검토에 동의합니다.</label>
            <button v-if="job?.status !== 'SUCCEEDED' && job?.status !== 'STALE'" type="button"
                    :disabled="busy || !consent" @click="analyze">{{ job?.status === 'FAILED' ? '분석 재시도' : 'AI 분석 요청' }}</button>
          </template>
          <div v-if="job" aria-live="polite">
            <p v-if="job.status === 'PENDING' || job.status === 'RUNNING'">계약 기준을 비교하고 있습니다.</p>
            <p v-else-if="job.status === 'STALE'">기준이 변경되었습니다. 현재 계약을 다시 확인해 주세요.</p>
            <p v-else-if="job.status === 'FAILED'">AI 검토를 완료하지 못했습니다. 요청은 등록되어 있으며 수동으로 협의할 수 있습니다.</p>
            <div v-else-if="job.result" class="fields">
              <h3>{{ labels[job.result.classification_candidate] }}</h3>
              <p>{{ job.result.explanation }}</p>
              <ul v-if="citations.length" aria-label="현행 계약 근거">
                <li v-for="citation in citations" :key="citation.id">{{ citation.text }} <small>{{ citation.id }}</small></li>
              </ul>
              <ul v-if="job.result.questions.length" aria-label="확인 질문">
                <li v-for="question in job.result.questions" :key="question">{{ question }}</li>
              </ul>
            </div>
          </div>
        </section>
      </div>
      <ReviewPanel v-if="agreement && selected" :key="selectedId" :workspace-id="selectedId"
                   :client="selected.mySide === 'CLIENT'" />
    </template>
  </main>
</template>

<style scoped>
.team-change { width: min(1100px, calc(100% - 2rem)); margin: 0 auto 4rem; overflow-wrap: anywhere; }
header { display: flex; justify-content: space-between; padding: 1.25rem 0; }
header a { font-weight: 800; }
h1 { margin: 1rem 0 1.5rem; }
.panel { padding: clamp(1rem, 3vw, 1.6rem); background: var(--paper); border: 1px solid var(--border); border-radius: 16px; }
.columns { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 320px), 1fr)); gap: 1rem; margin-top: 1rem; align-items: start; }
.fields, label { display: grid; gap: .75rem; }
.inline { display: flex; align-items: center; }
input:not([type=checkbox]), select, textarea { width: 100%; font: inherit; padding: .6rem; border: 1px solid var(--border); border-radius: 6px; }
button { justify-self: start; background: var(--blue); color: white; border: 0; border-radius: 7px; padding: .7rem 1rem; }
button:disabled { opacity: .65; }
ul { margin: 0; padding-inline-start: 1.2em; }
small { display: block; color: var(--muted); }
.error { margin: .75rem 0; color: #9a212e; }
</style>

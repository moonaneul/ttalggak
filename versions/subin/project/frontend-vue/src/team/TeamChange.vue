<script setup lang="ts">
import PersonMark from './PersonMark.vue'
import { ArrowLeft, FileText, FileCheck2, PackageCheck, Paperclip, Receipt, Workflow, GitCompare, Sparkles, CalendarDays, Wallet, CircleCheck, ChevronRight } from 'lucide-vue-next'
import { phaseName } from './policy-api'
import DocumentPanel from './DocumentPanel.vue'
import { computed, nextTick, onMounted, onUnmounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import { useAuthStore } from './auth-store'
import { won } from './contract-format'
import {
  api, ApiError, currentAgreement, currentProject, getPolicy, projectList,
  readAnalysis, registerRequest, startAnalysis,
} from './change-api'
import type { Agreement, ChangeRequest, Job, Policy, Project } from './change-api'
import WorkspaceHistory from './WorkspaceHistory.vue'
import AgreementVersions from './AgreementVersions.vue'
import ContractPreview from './ContractPreview.vue'
import RevisionPanel from './RevisionPanel.vue'
import ReviewPanel from './ReviewPanel.vue'
import DeliveryPanel from './DeliveryPanel.vue'
import SettlementPanel from './SettlementPanel.vue'
import EarlyClosurePanel from './EarlyClosurePanel.vue'

const route = useRoute()
const session = useAuthStore()
const routeId = (value: unknown) => typeof value === 'string' && /^[1-9][0-9]{0,18}$/.test(value) ? value : undefined
const linkedWorkspace = routeId(route.query.workspace)
const initialWorkspace = route.query.workspace === undefined ? session.activeWorkspace : linkedWorkspace
const sections = [
  { id: 'contract', label: '계약', icon: FileText },
  { id: 'change', label: '변경 요청', icon: GitCompare },
  { id: 'revision', label: '변경 협의', icon: Workflow },
  { id: 'delivery', label: '납품', icon: PackageCheck },
  { id: 'inspection', label: '검수', icon: FileCheck2 },
  { id: 'settlement', label: '정산', icon: Receipt },
  { id: 'documents', label: '자료', icon: Paperclip },
  { id: 'closure', label: '중도 종료', icon: FileCheck2 },
] as const
type Section = typeof sections[number]['id']

function linkedSection(): Section | undefined {
  if (routeId(route.query.closure)) return 'closure'
  if (routeId(route.query.request) || routeId(route.query.proposal)) return 'revision'
  if (route.query.section === 'review') return 'inspection'
  if (routeId(route.query.inspection) || routeId(route.query.help)) return 'inspection'
  if (routeId(route.query.payment) || route.query.section === 'completion' || route.query.section === 'feedback') return 'settlement'
  return sections.find(item => item.id === route.query.section)?.id
}

const projects = ref<Project[]>([])
const cursor = ref<string | null>(null)
const selectedId = ref('')
const linkedProject = computed(() => linkedWorkspace === selectedId.value)
const agreement = ref<Agreement | null>(null)
const description = ref('')
const requestTargets = ref<string[]>([])
const consent = ref(false)
const policy = ref<Policy | null>(null)
const request = ref<ChangeRequest | null>(null)
const job = ref<Job | null>(null)
const busy = ref(false)
const error = ref('')
const pending = new AbortController()
const requestsRefresh = ref(0)
const reviewRefresh = ref(0)
const deliveryRefresh = ref(0)
const settlementRefresh = ref(0)
async function refreshPhase() {
  const id = selectedId.value
  const workspace = await currentProject(id).catch(() => null)
  if (workspace && selected.value?.workspaceId === id) Object.assign(selected.value, { phase: workspace.phase, currentDeliveryId: workspace.currentDeliveryId })
}

function reviewRefreshAfterDecision() {
  void refreshPhase()
  deliveryRefresh.value++
  settlementRefresh.value++
  void refreshStage()
}
function projectClosedEarly(workspaceId: string) {
  if (selected.value?.workspaceId !== workspaceId) return
  selected.value.phase = 'CLOSED_EARLY'
  clearRequest()
  void refreshPhase()
  void refreshStage()
}
function projectCompleted(workspaceId: string) {
  if (selected.value?.workspaceId === workspaceId) selected.value.phase = 'CLOSED_NORMAL'
}
const openedInspection = ref<string | null>(null)
function refreshReview(id: string | null) {
  void refreshPhase()
  openedInspection.value = id
  reviewRefresh.value++
  void refreshStage()
  if (id) void jumpTo('inspection')
}
let registerAttempt: { body: string; key: string } | null = null
let analysisKey: string | null = null

const selected = computed(() => projects.value.find(project => project.workspaceId === selectedId.value))
const visibleSections = computed(() => sections.filter(item =>
  !(item.id === 'closure' && selected.value?.phase === 'CLOSED_NORMAL')
  && !(item.id === 'settlement' && selected.value?.phase === 'CLOSED_EARLY')))
const closed = computed(() => ['CLOSED_NORMAL', 'CLOSED_EARLY', 'NEGOTIATION_CLOSED'].includes(selected.value?.phase ?? ''))
const canRequest = computed(() => selected.value?.mySide === 'CLIENT' && selected.value.phase === 'DEVELOPING'
  && !selected.value.archived && !!agreement.value)
// Mark only wording already present in a clause. Do not infer counts or a new agreement.
function timing(text: string) {
  return Array.from(new Set(text.match(/(?:방문|예약|수업|행사)?\s*(?:전날|당일|다음\s*날|이틀\s*전|\d+\s*(?:시간|분|일)\s*(?:전|후))|(?:추가\s*)?(?:\d+|한|두|세)\s*(?:회|번|통)|추가\s*(?:문자|발송)/g)?.map(word => word.trim())))
}
const scopeLabel = { INCLUDED: '포함', EXCLUDED: '제외', DEFERRED: '미정' }
const stages = [
  ['NEGOTIATING', '계약'], ['DEVELOPING', '개발'], ['REVIEWING', '검수'], ['REVIEW_ACCEPTED', '정산'], ['CLOSED_NORMAL', '완료'],
]
const phaseIndex = computed(() => stages.findIndex(([phase]) => phase === selected.value?.phase))
const task = computed(() => {
  const phase = selected.value?.phase
  if (phase === 'CLOSED_EARLY') return { title: '중도 종료 기록', id: 'closure', action: '종료 기록 보기', info: '양측이 합의한 종료 조건과 지급 내역을 확인하세요.' }
  if (phase === 'REVIEWING') return { title: '납품과 검수', id: 'inspection', action: '검수 내역 보기', info: '현재 납품본을 열고 계약의 확인 방법과 예상 결과를 대조하세요.' }
  if (phase === 'REVIEW_ACCEPTED' || phase === 'CLOSED_NORMAL') return { title: '지급과 완료', id: 'settlement', action: '정산 기록 보기', info: '지급 기록과 수령 확인 상태를 확인하세요. 실제 송금은 이루어지지 않아요.' }
  return { title: selected.value ? '계약 변경 비교' : '계약과 검수', id: 'comparison', action: '계약과 요청 비교', info: selected.value ? '기존 계약과 새 요청을 비교하세요. 변경안은 양쪽이 동의한 뒤에 적용돼요.' : '프로젝트를 선택하면 현행 계약과 납품 내역을 확인할 수 있어요.' }
})
const closureOpen = ref(false)
async function jumpTo(id: string) {
  if (id === 'closure') closureOpen.value = true
  await nextTick()
  const target = document.getElementById('work-' + id)
  if (target instanceof HTMLDetailsElement) target.open = true
  target?.focus({ preventScroll: true })
  target?.scrollIntoView({ block: 'start' })
}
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
    return { id, text: item?.description || criterion?.expectedResult || '이 번호에 해당하는 계약 원문을 찾지 못했어요.' }
  })
})

async function act(operation: () => Promise<void>) {
  if (busy.value) return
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
  const page = await projectList(append ? cursor.value ?? undefined : undefined, Boolean(linkedWorkspace))
  projects.value = append ? [...projects.value, ...page.items] : page.items
  cursor.value = page.nextCursor
}

onMounted(async () => {
  await act(async () => {
    await loadProjects()
    if (route.query.workspace !== undefined && !linkedWorkspace) throw new ApiError(404, 'RESOURCE_NOT_FOUND')
    if (!initialWorkspace) return
    while (cursor.value && !projects.value.some(project => project.workspaceId === initialWorkspace)) {
      await loadProjects(true)
    }
    if (projects.value.some(project => project.workspaceId === initialWorkspace && project.currentRevisionId)) {
      selectedId.value = initialWorkspace
    } else {
      throw new ApiError(404, 'RESOURCE_NOT_FOUND')
    }
  })
  if (selectedId.value) await openProject()
  const target = linkedProject.value ? linkedSection() : undefined
  if (target && agreement.value) await jumpTo(target)
})
onUnmounted(() => pending.abort())

let latestStage = 0
const stageNotice = ref('')
async function refreshStage() {
  const wanted = selectedId.value
  const sequence = ++latestStage
  stageNotice.value = ''
  try {
    let cursor: string | undefined
    do {
      const page = await projectList(cursor, true)
      if (wanted !== selectedId.value || sequence !== latestStage) return
      const current = page.items.find(item => item.workspaceId === wanted)
      if (current) {
        projects.value = projects.value.map(item => item.workspaceId === wanted
          ? { currentDeliveryId: item.currentDeliveryId, ...current } : item)
        return
      }
      cursor = page.nextCursor ?? undefined
    } while (cursor)
  } catch { /* retain the current form, never repeat a write */ }
  if (wanted === selectedId.value && sequence === latestStage) stageNotice.value = '최신 진행 상태를 불러오지 못했어요.'
}
function openProject() {
  latestStage++
  stageNotice.value = ''
  session.selectProject(selected.value)
  closureOpen.value = selected.value?.phase === 'CLOSED_EARLY' || (linkedProject.value && linkedSection() === 'closure')
  openedInspection.value = linkedProject.value ? routeId(route.query.inspection) ?? null : null
  agreement.value = null
  policy.value = null
  job.value = null
  request.value = null
  consent.value = false
  description.value = ''
  requestTargets.value = []
  registerAttempt = null
  analysisKey = null
  if (!selectedId.value) return
  return act(async () => {
    const [basis, workspace, terms] = await Promise.all([
      currentAgreement(selectedId.value), currentProject(selectedId.value), getPolicy().catch(() => null),
    ])
    if (basis.workspaceId !== selectedId.value || workspace.currentRevisionId !== basis.revisionId)
      throw new ApiError(409, 'STALE_REVISION')
    if (selected.value) Object.assign(selected.value, { phase: workspace.phase, stateEpoch: workspace.stateEpoch, currentDeliveryId: workspace.currentDeliveryId })
    agreement.value = basis
    policy.value = terms
  })
}

function clearRequest() {
  request.value = job.value = null
  description.value = ''
  requestTargets.value = []
  consent.value = false
  registerAttempt = null
  analysisKey = null
}

function register() {
  if (!canRequest.value || !description.value.trim() || request.value) return
  return act(async () => {
    const basis = await currentAgreement(selectedId.value)
    const workspace = await currentProject(selectedId.value)
    if (basis.workspaceId !== selectedId.value || basis.snapshotHash !== agreement.value?.snapshotHash) throw new ApiError(409, 'STALE_REVISION')
    const targets = [...requestTargets.value]
    const body = JSON.stringify([basis.revisionId, workspace.stateEpoch, description.value.trim(), targets])
    if (registerAttempt?.body !== body) registerAttempt = { body, key: crypto.randomUUID() }
    request.value = await registerRequest(selectedId.value, basis.revisionId, workspace.stateEpoch,
      description.value.trim(), registerAttempt.key, targets)
    requestsRefresh.value++
  })
}

function invalidateAnalysis(id: string) {
  if (request.value?.workRequestId === id) clearRequest()
}
function showAnalysis(row: ChangeRequest) {
  if (!canRequest.value || busy.value) return
  return act(async () => {
    void jumpTo('comparison')
    request.value = row
    description.value = row.description
    consent.value = false
    analysisKey = null
    job.value = null
    const result = await api<{ job: Job | null; basisCurrent: boolean }>('/work-requests/' + row.workRequestId + '/analyses')
    if (!result.basisCurrent) throw new ApiError(409, 'STALE_REVISION')
    job.value = result.job
  })
}
function analyze() {
  return act(async () => {
    if (!consent.value || !request.value || !policy.value) return
    if (job.value?.status === 'FAILED' || job.value?.status === 'STALE') analysisKey = null
    if (job.value?.status !== 'PENDING' && job.value?.status !== 'RUNNING') {
      analysisKey ??= crypto.randomUUID()
      job.value = await startAnalysis(request.value, policy.value.version, analysisKey)
    }
    const runId = job.value.aiRunId
    for (let attempt = 0; attempt < 112 && !pending.signal.aborted; attempt++) {
      const latest = await readAnalysis(runId, pending.signal)
      if (latest.status === 'SUCCEEDED') {
        const current = await currentAgreement(selectedId.value)
        if (current.snapshotHash !== agreement.value?.snapshotHash) throw new ApiError(409, 'STALE_REVISION')
      }
      job.value = latest
      if (latest.status !== 'PENDING' && latest.status !== 'RUNNING') return
      await new Promise(resolve => setTimeout(resolve, 800))
    }
    if (!pending.signal.aborted) error.value = '아직 분석 중이에요. 잠시 후 ‘분석 결과 확인’을 눌러 주세요.'
  })
}
</script>

<template>
  <div class="team-change">
    <RouterLink to="/home" class="project-back"><ArrowLeft :size="16" aria-hidden="true" />내 작업</RouterLink>
    <RouterLink :to="{ name: 'my-projects' }" class="text-link">내 프로젝트 목록</RouterLink>
    <div class="page-head">
      <div><h1>{{ task.title }}</h1>
      <p class="muted">{{ task.info }}</p></div>
      <div class="project-picker">
        <label>내 프로젝트
          <select v-model="selectedId" :disabled="busy" @change="openProject">
            <option value="">프로젝트 선택</option>
            <option v-for="project in projects" :key="project.workspaceId"
                    :value="project.workspaceId" :disabled="!project.currentRevisionId">{{ project.title }}</option>
          </select>
        </label>
        <button v-if="cursor" type="button" :disabled="busy" @click="act(() => loadProjects(true))">프로젝트 더 보기</button>
      </div>
    </div>
    <p v-if="error" role="alert" class="error">{{ error }}</p>
    <div v-if="!selectedId && !busy && !error" class="panel empty">
      <h2>{{ projects.some(p => p.currentRevisionId) ? '확인할 프로젝트를 선택하세요' : '아직 확인할 계약이 없어요' }}</h2>
      <p class="muted">양측이 계약을 확정한 프로젝트에서 변경 요청과 납품 내역을 볼 수 있어요.</p>
      <RouterLink to="/home" class="text-link">내 작업 보기</RouterLink>
    </div>
    <p v-if="busy && !agreement" role="status">계약을 확인하는 중…</p>
    <p v-if="selected?.archived" class="message">
      <RouterLink :to="{ name: 'my-projects', query: { archive: 'only' } }" class="text-link">보관함</RouterLink>{{
        selected.phase === 'CLOSED_NORMAL' ? '에 보관된 프로젝트예요.' : '에서 복구하면 작업을 이어갈 수 있어요.'
      }}
    </p>
    <template v-if="agreement && selected">

      <section class="project-context" aria-label="프로젝트 요약">
        <div><small>{{ selected.mySide === 'CLIENT' ? '의뢰인' : '개발자' }} · {{ phaseName(selected.phase) }}{{ selected.archived ? ' · 보관함' : '' }}</small>
          <h2>{{ selected.title }}</h2>
          <span v-if="selected.counterpartNickname" class="counterpart"><PersonMark :name="selected.counterpartNickname" :size="28"/>{{ selected.mySide === 'CLIENT' ? '개발자' : '의뢰인' }} · {{ selected.counterpartNickname }}</span></div>
        <div class="contract-meta">
          <span><FileText :size="16" aria-hidden="true"/>현행 계약 <b>v{{ agreement.versionNo }}</b></span>
          <span v-if="agreement.contract.amountWon != null"><Wallet :size="16" aria-hidden="true"/>계약 총액 <b>{{ won(agreement.contract.amountWon) }}</b></span>
          <span v-if="agreement.contract.durationDays != null"><CalendarDays :size="16" aria-hidden="true"/>개발 기간 <b>{{ agreement.contract.durationDays }}일</b></span>
          <span><PackageCheck :size="16" aria-hidden="true"/>결과물
            <button v-if="selected.currentDeliveryId" type="button" class="summary-link" @click="jumpTo('delivery')">납품본 확인 <ChevronRight :size="14" aria-hidden="true"/></button>
            <b v-else>제출 대기</b>
          </span>
        </div>
      </section>
      <p v-if="stageNotice" role="status">{{ stageNotice }} <button @click="refreshStage">진행 상태 새로고침</button></p>
      <div v-else-if="phaseIndex >= 0" class="project-stage">
        <ol aria-label="계약 진행 단계">
          <li v-for="([phase,label], i) in stages" :key="phase" :aria-current="i === phaseIndex ? 'step' : undefined">
            <ChevronRight v-if="i" :size="13" aria-hidden="true"/>
            <span><CircleCheck v-if="i < phaseIndex" :size="14" aria-hidden="true"/>{{ label }}</span>
          </li>
        </ol>
        <p v-if="!selected.archived && selected.nextAction">{{ selected.nextAction.label }}</p>
        <button v-if="task.id !== 'comparison'" type="button" class="primary stage-go" @click="jumpTo(task.id)">{{ task.action }}<ChevronRight :size="16" aria-hidden="true"/></button>
      </div>
      <nav class="work-jumps" aria-label="계약 업무 바로가기">
        <button v-for="item in visibleSections" :key="item.id" type="button" @click="jumpTo(item.id)">
          <component :is="item.icon" :size="16" aria-hidden="true" /> {{ item.label }}
        </button>
      </nav>
      <div id="work-comparison" tabindex="-1" class="columns">
        <section class="panel fields agreed">
          <h2><FileText :size="20" aria-hidden="true"/>현행 계약 v{{ agreement.versionNo }}</h2>
          <ul class="terms-list">
            <li v-for="item in agreement.contract.items" :key="item.requirementId">
              <strong>{{ item.name || item.title }}</strong>
              <span v-if="item.scopeType" class="badge" :class="{ outside: item.scopeType !== 'INCLUDED' }">{{ scopeLabel[item.scopeType] }}</span>
              <p class="preserve">{{ item.description }}</p>
              <span class="time-word" v-for="word in timing(item.description)" :key="word">{{ word }}</span>
            </li>
          </ul>
          <details id="work-contract" tabindex="-1" class="contract-details">
            <summary>확정 계약 전체 보기</summary>
            <ContractPreview :proposal="agreement" />
          </details>
          <RouterLink :to="{ name: 'contract-copy', params: { workspaceId: selectedId, version: agreement.versionNo } }" class="button-link">
            계약 사본 보기
          </RouterLink>
          <WorkspaceHistory :key="selectedId + ':' + agreement.revisionId + ':history'" :workspace="selectedId"
            :progress-revision="selected?.mySide === 'DEVELOPER' && selected.phase === 'DEVELOPING' && !selected.archived ? agreement.revisionId : undefined" />
          <AgreementVersions :key="selectedId + ':' + agreement.revisionId" :workspace="selectedId"
            :current-id="agreement.revisionId" :busy="busy" @refresh="openProject(); refreshStage()" />

        </section>
        <section id="work-change" tabindex="-1" class="panel fields requested">
          <h2><GitCompare :size="20" aria-hidden="true"/>변경 요청</h2>
          <form v-if="canRequest && !request" class="fields" @submit.prevent="register">
            <label>요청 내용<textarea v-model="description" required maxlength="4000" rows="4" placeholder="기존 조건과 달라지는 내용이나 수정이 필요한 상황을 적어 주세요."></textarea></label>
            <p class="muted">질문, 보완, 변경이 섞여 있으면 요청을 나눠 작성해 주세요.</p>
            <fieldset v-if="agreement.contract.items.length" class="fields">
              <legend>관련 계약 항목 (선택)</legend>
              <label v-for="item in agreement.contract.items" :key="item.requirementId" class="inline">
                <input v-model="requestTargets" type="checkbox" :value="item.requirementId"> {{ item.title ?? item.name }}
              </label>
            </fieldset>
            <button class="primary" type="submit" :disabled="busy || !description.trim()">변경 요청 등록</button>
          </form>
          <template v-else-if="canRequest && request">
            <div class="request-copy"><small>요청 #{{ request.workRequestId }}</small><p class="preserve">{{ request.description }}</p>
              <span class="time-word" v-for="word in timing(request.description)" :key="word">{{ word }}</span>
              <p class="muted">양측이 변경안에 동의할 때까지 현행 계약이 유지돼요.</p>
            </div>
            <button v-if="canRequest" class="new-request" type="button" :disabled="busy" @click="clearRequest">새 요청 작성</button>
            <details v-if="policy"><summary>AI 이용 안내</summary><p>{{ policy.content }}</p></details>
            <p v-if="!policy">AI 이용 안내를 불러오지 못했어요. 프로젝트를 다시 선택해 주세요.</p>
            <label class="inline" v-if="policy"><input v-model="consent" type="checkbox" :disabled="busy"> 이 요청의 AI 검토에 동의합니다.</label>
            <button class="primary" v-if="policy && job?.status !== 'SUCCEEDED'" type="button"
                    :disabled="busy || !consent" @click="analyze">{{ job?.status === 'FAILED' ? '분석 재시도' : job?.status === 'PENDING' || job?.status === 'RUNNING' ? '분석 결과 확인' : 'AI 분석 요청' }}</button>
          </template>
          <p v-else-if="selected.archived">보관함에서 프로젝트를 복구한 뒤 다시 확인해 주세요.</p>
          <p v-else-if="selected.phase !== 'DEVELOPING'">새 변경 요청은 개발 중에만 작성할 수 있어요. 기존 요청과 개정 기록은 변경 협의에서 확인하세요.</p>
          <p v-else>의뢰인이 등록한 요청을 변경 협의에서 확인하고 보완 결과나 개정안을 제출하세요.</p>
          <div v-if="canRequest && job" class="change-advice" aria-live="polite">
            <h3><Sparkles :size="18" aria-hidden="true"/>AI 검토 의견</h3>
            <p v-if="job.status === 'PENDING' || job.status === 'RUNNING'">계약 기준을 비교하고 있습니다.</p>
            <p v-else-if="job.status === 'STALE'">기준이 변경되었습니다. 현재 계약을 다시 확인해 주세요.</p>
            <p v-else-if="job.status === 'FAILED'">AI 검토를 완료하지 못했습니다. 요청은 등록되어 있으며 수동으로 협의할 수 있습니다. ‘변경 협의’에서 요청을 선택해 주세요.</p>
            <div v-else-if="job.result" class="fields">
              <h4 :data-classification="job.result.classification_candidate">{{ labels[job.result.classification_candidate] }}</h4>
              <p class="preserve">{{ job.result.explanation }}</p>
              <strong v-if="citations.length">현행 계약 근거</strong>
              <ul v-if="citations.length" aria-label="현행 계약 근거">
                <li v-for="citation in citations" :key="citation.id">
                  <span class="preserve">{{ citation.text }}</span>
                  <details><summary>근거 번호 확인</summary><small>{{ citation.id }}</small></details>
                </li>
              </ul>
              <strong v-if="job.result.questions.length">상대방에게 확인할 질문</strong>
              <ul v-if="job.result.questions.length" aria-label="확인 질문">
                <li v-for="question in job.result.questions" :key="question">{{ question }}</li>
              </ul>
              <p class="muted">금액과 일정은 양측이 변경에 합의해야 바뀌어요.</p>
            </div>
          </div>
        </section>
      </div>
      <DocumentPanel id="work-documents" tabindex="-1" :key="selectedId" scope="workspace" :target-id="selectedId"
        :standalone="linkedProject && route.query.section === 'documents'"
        :upload-disabled="selected.archived || closed" />
      <RevisionPanel id="work-revision" :key="selectedId + ':' + agreement.revisionId + ':' + requestsRefresh"
          :workspace="selectedId" :client="selected.mySide === 'CLIENT'" :agreement="agreement" :archived="selected.archived" :phase="selected.phase"
          :initial-request="linkedProject ? routeId(route.query.request) : undefined"
          :initial-proposal="linkedProject ? routeId(route.query.proposal) : undefined"
          :analysis-busy="busy" @request-updated="invalidateAnalysis"
          @refresh="openProject(); refreshStage()" @analyze="showAnalysis" />
      <DeliveryPanel id="work-delivery" :key="selectedId + ':' + deliveryRefresh" :agreement="agreement" :workspace-id="selectedId"
                       :side="selected.mySide" :archived="selected.archived || closed"
                       :show-delivery="linkedProject && route.query.section === 'delivery'" @review-changed="refreshReview" @delivery-changed="refreshPhase" />
      <ReviewPanel id="work-inspection" :key="selectedId + ':' + reviewRefresh" :workspace-id="selectedId"
                     :client="selected.mySide === 'CLIENT'" :archived="selected.archived || closed" :initial-inspection="openedInspection"
                     :agreement="agreement"
                     :initial-help="linkedProject ? routeId(route.query.help) : undefined"
                     :show-current="!openedInspection && linkedProject && linkedSection() === 'inspection'"
                     @inspection-updated="reviewRefreshAfterDecision" />
      <SettlementPanel id="work-settlement" @phase-updated="refreshStage" v-if="selected.phase !== 'CLOSED_EARLY'" :key="selectedId + ':' + settlementRefresh"
                       :workspace-id="selectedId" :agreement="agreement" :side="selected.mySide" :archived="selected.archived"
                       :initial-payment="linkedProject ? routeId(route.query.payment) : undefined"
                       :show-settlement="linkedProject && route.query.section === 'settlement'"
                       :show-completion="linkedProject && route.query.section === 'completion'"
                       :show-feedback="linkedProject && route.query.section === 'feedback'" @completed="projectCompleted" />
      <section id="work-closure" tabindex="-1" v-if="selected.phase !== 'CLOSED_NORMAL'">
        <button v-if="!closureOpen" type="button" @click="jumpTo('closure')">중도 종료 협의 열기</button>
        <EarlyClosurePanel v-else :key="selectedId" :workspace-id="selectedId" :archived="selected.archived"
          :initial-proposal="linkedProject ? routeId(route.query.closure) : undefined" @closed="projectClosedEarly" />
      </section>
    </template>
  </div>
</template>

<style scoped src="./project-stage.css"></style>
<style scoped>
.preserve { white-space: pre-wrap; overflow-wrap: anywhere; }
.contract-details summary { cursor: pointer; color: var(--blue-dark); font-weight: 650; }
.contract-details[open] { display: grid; gap: 12px; }
.contract-meta .summary-link { display: inline-flex; align-items: center; min-height: 44px; padding: 0 6px; color: var(--blue-dark); font-weight: 650; }
.work-jumps button { display: inline-flex; align-items: center; gap: 6px; min-height: 44px; }
.columns > * { min-width: 0; }
#work-closure { margin-top: 18px; }
</style>

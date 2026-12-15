<script setup lang="ts">
import { ArrowLeft, FileText, GitCompare, Sparkles, CalendarDays, Wallet, CircleCheck, ChevronRight } from 'lucide-vue-next'
import { phaseName } from './policy-api'
import DocumentPanel from './DocumentPanel.vue'
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import { useAuthStore } from './auth-store'
import {
  api, ApiError, currentAgreement, currentProject, getPolicy, projectList,
  readAnalysis, registerRequest, startAnalysis,
} from './change-api'
import type { Agreement, ChangeRequest, Job, Policy, Project } from './change-api'
import WorkspaceHistory from './WorkspaceHistory.vue'
import AgreementVersions from './AgreementVersions.vue'
import RevisionPanel from './RevisionPanel.vue'
import ReviewPanel from './ReviewPanel.vue'
import DeliveryPanel from './DeliveryPanel.vue'
import SettlementPanel from './SettlementPanel.vue'

const route = useRoute()
const session = useAuthStore()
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
const reviewRefresh = ref(0)
const deliveryRefresh = ref(0)
const settlementRefresh = ref(0)
function reviewRefreshAfterDecision() {
  deliveryRefresh.value++
  settlementRefresh.value++
}
const openedInspection = ref<string | null>(null)
function refreshReview(id: string | null) {
  openedInspection.value = id
  reviewRefresh.value++
}
let registerAttempt: { body: string; key: string } | null = null
let analysisKey: string | null = null

const selected = computed(() => projects.value.find(project => project.workspaceId === selectedId.value))
const canRequest = computed(() => session.projectRole === 'CLIENT' && selected.value && !selected.value.archived && !!agreement.value)
// Mark only wording already present in a clause. Do not infer counts or a new agreement.
function timing(text: string) {
  return Array.from(new Set(text.match(/(?:방문|예약|수업|행사)?\s*(?:전날|당일|다음\s*날|이틀\s*전|\d+\s*(?:시간|분|일)\s*(?:전|후))|(?:추가\s*)?(?:\d+|한|두|세)\s*(?:회|번|통)|추가\s*(?:문자|발송)/g)?.map(word => word.trim())))
}
const scopeLabel = { INCLUDED: '포함', EXCLUDED: '제외', DEFERRED: '보류' }
const stages = [
  ['NEGOTIATING', '계약'], ['DEVELOPING', '개발'], ['REVIEWING', '검수'], ['REVIEW_ACCEPTED', '정산'], ['CLOSED_NORMAL', '완료'],
]
const phaseIndex = computed(() => stages.findIndex(([phase]) => phase === selected.value?.phase))
const anchors = [
  ['comparison', '계약과 변경 요청'], ['revision', '변경 협의'], ['delivery', '납품'], ['inspection', '검수'], ['settlement', '지급·완료'],
]
function jumpTo(id: string) {
  const target = document.getElementById('work-' + id)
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
  const workspace = typeof route.query.workspace === 'string' ? route.query.workspace : session.activeWorkspace
  await act(async () => {
    await loadProjects()
    if (typeof workspace !== 'string') return
    while (cursor.value && !projects.value.some(project => project.workspaceId === workspace)) {
      await loadProjects(true)
    }
    if (projects.value.some(project => project.workspaceId === workspace && project.currentRevisionId)) {
      selectedId.value = workspace
    }
  })
  if (selectedId.value) await openProject()
})
onUnmounted(() => pending.abort())

function openProject() {
  session.selectProject(selected.value)
  openedInspection.value = null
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
    const [basis, terms] = await Promise.all([currentAgreement(selectedId.value), getPolicy().catch(() => null)])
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

function showAnalysis(row: ChangeRequest) {
  if (busy.value) return
  return act(async () => {
    jumpTo('comparison')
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
    if (!pending.signal.aborted) error.value = '아직 처리 중입니다. 다시 조회할 수 있습니다.'
  })
}
</script>

<template>
  <div class="team-change">
    <RouterLink to="/" class="project-back"><ArrowLeft :size="15" aria-hidden="true" />내 작업</RouterLink>
    <div class="page-head">
      <div><h1>계약 변경 비교</h1>
      <p class="muted">확정한 계약과 새 요청을 비교하고, 같은 기준으로 납품본을 검수하세요.</p></div>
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
      <RouterLink to="/" class="text-link">내 작업 보기</RouterLink>
    </div>
    <p v-if="busy && !agreement" role="status">계약을 확인하는 중…</p>
    <template v-if="agreement && selected">
      <section class="project-context" aria-label="프로젝트 요약">
        <div><small>{{ selected.mySide === 'CLIENT' ? '의뢰인' : '개발자' }} · {{ phaseName(selected.phase) }}{{ selected.archived ? ' · 보관함' : '' }}</small>
          <h2>{{ selected.title }}</h2></div>
        <div class="contract-meta">
          <span><FileText :size="16" aria-hidden="true"/>현행 계약 <b>v{{ agreement.versionNo }}</b></span>
          <span v-if="agreement.contract.amountWon != null"><Wallet :size="16" aria-hidden="true"/>계약금 <b>{{ agreement.contract.amountWon.toLocaleString('ko-KR') }}원</b></span>
          <span v-if="agreement.contract.durationDays != null"><CalendarDays :size="16" aria-hidden="true"/>개발 기간 <b>{{ agreement.contract.durationDays }}일</b></span>
        </div>
      </section>
      <div v-if="phaseIndex >= 0" class="project-stage">
        <ol aria-label="계약 진행 단계">
          <li v-for="([phase,label], i) in stages" :key="phase" :aria-current="i === phaseIndex ? 'step' : undefined">
            <ChevronRight v-if="i" :size="13" aria-hidden="true"/>
            <span><CircleCheck v-if="i < phaseIndex" :size="14" aria-hidden="true"/>{{ label }}</span>
          </li>
        </ol>
        <p v-if="!selected.archived && selected.nextAction">{{ selected.nextAction.label }}</p>
      </div>
      <nav class="work-jumps" aria-label="계약 업무 바로가기">
        <button v-for="[id,label] in anchors" :key="id" type="button" @click="jumpTo(id)">{{ label }}</button>
      </nav>
    </template>
    <div v-if="agreement" id="work-comparison" tabindex="-1" class="columns">
        <section class="panel fields agreed">
          <h2><FileText :size="20" aria-hidden="true"/>현행 계약 v{{ agreement.versionNo }}</h2>
          <ul class="terms-list">
            <li v-for="item in agreement.contract.items" :key="item.requirementId">
              <strong>{{ item.name || item.title }}</strong>
              <span v-if="item.scopeType" class="badge" :class="{ outside: item.scopeType !== 'INCLUDED' }">{{ scopeLabel[item.scopeType] }}</span>
              <p>{{ item.description }}</p>
              <span class="time-word" v-for="word in timing(item.description)" :key="word">{{ word }}</span>
            </li>
          </ul>
          <WorkspaceHistory :key="selectedId + ':' + agreement.revisionId + ':history'" :workspace="selectedId" />
          <AgreementVersions :key="selectedId + ':' + agreement.revisionId" :workspace="selectedId"
            :current-id="agreement.revisionId" :busy="busy" @refresh="openProject" />

        </section>
        <section class="panel fields requested">
          <h2><GitCompare :size="20" aria-hidden="true"/>변경 요청</h2>
          <form v-if="canRequest && !request" class="fields" @submit.prevent="register">
            <label>요청 내용<textarea v-model="description" required maxlength="4000" rows="4" placeholder="기존 조건과 달라지는 내용이나 수정이 필요한 상황을 적어 주세요."></textarea></label>
            <button class="primary" type="submit" :disabled="busy || !description.trim()">변경 요청 등록</button>
          </form>
          <p v-else-if="!canRequest">현재 프로젝트에서는 변경 요청을 등록할 수 없어요.</p>
          <template v-else-if="request">
            <div class="request-copy"><small>요청 #{{ request.workRequestId }}</small><p>{{ request.description }}</p>
              <span class="time-word" v-for="word in timing(request.description)" :key="word">{{ word }}</span>
              <p class="muted">양측이 변경안에 동의할 때까지 현행 계약이 유지돼요.</p>
            </div>
            <details v-if="policy"><summary>AI 이용 안내</summary><p>{{ policy.content }}</p></details>
            <p v-if="!policy">AI 이용 안내를 불러오지 못했어요. 프로젝트를 다시 선택해 주세요.</p>
            <label class="inline" v-if="policy"><input v-model="consent" type="checkbox" :disabled="busy"> 이 요청의 AI 검토에 동의합니다.</label>
            <button class="primary" v-if="policy && job?.status !== 'SUCCEEDED'" type="button"
                    :disabled="busy || !consent" @click="analyze">{{ job?.status === 'FAILED' ? '분석 재시도' : 'AI 분석 요청' }}</button>
          </template>
          <div v-if="job" class="change-advice" aria-live="polite">
            <h3><Sparkles :size="18" aria-hidden="true"/>AI 검토 의견</h3>
            <p v-if="job.status === 'PENDING' || job.status === 'RUNNING'">계약 기준을 비교하고 있습니다.</p>
            <p v-else-if="job.status === 'STALE'">기준이 변경되었습니다. 현재 계약을 다시 확인해 주세요.</p>
            <p v-else-if="job.status === 'FAILED'">AI 검토를 완료하지 못했습니다. 요청은 등록되어 있으며 수동으로 협의할 수 있습니다.</p>
            <div v-else-if="job.result" class="fields">
              <h4 :data-classification="job.result.classification_candidate">{{ labels[job.result.classification_candidate] }}</h4>
              <p>{{ job.result.explanation }}</p>
              <strong v-if="citations.length">현행 계약 근거</strong>
              <ul v-if="citations.length" aria-label="현행 계약 근거">
                <li v-for="citation in citations" :key="citation.id">
                  {{ citation.text }}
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
      <DocumentPanel v-if="agreement && selected" :key="selectedId" scope="workspace" :target-id="selectedId"
        :upload-disabled="['NEGOTIATION_CLOSED', 'CLOSED_EARLY', 'CLOSED_NORMAL'].includes(selected.phase)" />
      <RevisionPanel id="work-revision" tabindex="-1" v-if="agreement && selected" :key="selectedId + ':' + agreement.revisionId + ':' + request?.workRequestId"
        :workspace="selectedId" :client="selected.mySide === 'CLIENT'" :agreement="agreement" :archived="selected.archived"
        @refresh="openProject" @analyze="showAnalysis" />
      <DeliveryPanel id="work-delivery" tabindex="-1" v-if="agreement && selected" :key="selectedId + ':' + deliveryRefresh" :agreement="agreement" :workspace-id="selectedId"
                     :side="selected.mySide" :archived="selected.archived" @review-changed="refreshReview" />
      <ReviewPanel id="work-inspection" tabindex="-1" v-if="agreement && selected" :key="selectedId + ':' + reviewRefresh" :workspace-id="selectedId"
                   :client="selected.mySide === 'CLIENT'" :archived="selected.archived" :initial-inspection="openedInspection"
                   @inspection-updated="reviewRefreshAfterDecision" />
      <SettlementPanel id="work-settlement" tabindex="-1" v-if="agreement && selected" :key="selectedId + ':' + settlementRefresh"
                       :workspace-id="selectedId" :agreement="agreement" :side="selected.mySide" :archived="selected.archived" />
  </div>
</template>

<style scoped>
.time-word { display:inline-block; font-size:.86rem; line-height:1.7; border-radius:5px; padding:0 7px; margin:3px 6px 0 0; background:#edf3ff; color:#163f9f; }
.request-copy .time-word { background:#fff0da; color:#804410; }
.team-change { overflow-wrap:anywhere; }
.project-back, .contract-meta, .contract-meta span, .project-stage, .project-stage :is(ol,li,span), .work-jumps, .columns h2, .change-advice h3 { display:flex; align-items:center; gap:8px; }
.project-back { margin-bottom:12px; font-size:14px; color:var(--muted); width:fit-content; }
.project-picker { min-width:0; max-width:100%; }
.project-picker label { min-width:min(295px,100%); }
.project-picker select { max-width:100%; text-overflow:ellipsis; }
.project-context { display:flex; align-items:center; justify-content:space-between; gap:12px; flex-wrap:wrap; background:#edf3ff; border:1px solid #dce6fa; border-radius:11px; padding:15px 18px; }
.project-context h2 { margin-top:3px; font-size:21px; }
.contract-meta { flex-wrap:wrap; gap:8px 18px; font-size:14px; }
.contract-meta b { font-size:16px; }
.contract-meta svg,.columns h2 svg,.change-advice svg { color:var(--blue); }
.project-stage { flex-wrap:wrap; gap:10px 22px; padding:16px 0; border-bottom:1px solid var(--line); font-size:14px; color:var(--muted); }
.project-stage ol { margin:0; padding:0; list-style:none; gap:5px; flex-wrap:wrap; }
.project-stage :is(li,span) { gap:4px; }
.project-stage li>svg { color:#8796ad; }
.project-stage span svg { color:#247058; }
.project-stage [aria-current=step] span { background:#e5edff; color:var(--blue-dark); font-weight:700; padding:2px 7px; border-radius:5px; }
.work-jumps { gap:18px; overflow-x:auto; border-bottom:1px solid var(--line); margin:6px 0 18px; }
.work-jumps button { border:0; border-bottom:2px solid transparent; background:none; border-radius:0; padding:10px 3px; flex-shrink:0; color:var(--muted); }
.work-jumps button:is(:focus-visible,:hover) { border-bottom-color:var(--blue); color:var(--blue); }
.team-change > [tabindex] { scroll-margin-top:18px; }
.columns { display:grid; grid-template-columns: 1fr 1fr; gap:16px; align-items:start; }
.team-change .columns .fields { gap:13px; }
.columns h2 { border-bottom:1px solid var(--border); padding-bottom:14px; }
.columns .primary { align-self:flex-start; }
.terms-list { list-style:none; padding:0; margin:0; }
.terms-list li { padding:10px 0; border-bottom:1px solid var(--line); }
.terms-list li:first-child { padding-top:0; }
.terms-list li p, .request-copy p { margin-top:4px; color:var(--reading); white-space:pre-wrap; }
.terms-list .badge { margin-left:8px; color:#22534b; background:#e7f6f1; }
.terms-list .outside { color:#8b4b0e; background:#fff3e1; }
.change-advice, .request-copy { background:#f0f5ff; padding:15px; border-radius:9px; }
.request-copy { background:var(--soft); }
.change-advice h3 { margin:0 0 14px; font-size:16px; }
.change-advice h4 { font-size:20px; margin:0; color:#884b0e; }
.change-advice h4[data-classification=IN_SCOPE_CORRECTION_CANDIDATE] { color:#19644d; }
.change-advice ul { margin:0; padding-inline-start:18px; }
.change-advice li { margin-bottom:4px; }
@media(max-width:850px){
  .columns { grid-template-columns:1fr; }
  .project-context { padding:14px; }
  .project-picker { width:100%; }
  .page-head { flex-direction:column; align-items:stretch !important; }
  .contract-meta { gap:6px 12px; }
  .contract-meta b { font-size:14px; }
  .work-jumps { gap:12px; }
  .work-jumps button { font-size:13px; }
}
</style>

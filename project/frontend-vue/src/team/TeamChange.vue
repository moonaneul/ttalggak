<script setup lang="ts">
import { displayText } from "./display-label"
import { useAuthStore } from './auth-store'
import { canStartTrade } from './access'
import { requestParts } from './change-parts'
import HelpTip from "./HelpTip.vue"
import DocumentPanel from './DocumentPanel.vue'
import { computed, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import { ArrowLeft, ArrowRight, FileCheck2, FileText, PackageCheck, Paperclip, Receipt, Workflow } from 'lucide-vue-next'
import { phaseName } from './policy-api'
import {
  ApiError, currentAgreement, currentProject, projectList, registerRequest,
} from './change-api'
import type { Agreement, ChangeRequest, Project } from './change-api'
import type { Proposal } from './intake-api'
import AgreementSummary from './AgreementSummary.vue'
import WorkspaceHistory from './WorkspaceHistory.vue'
import AgreementVersions from './AgreementVersions.vue'
import ContractPreview from './ContractPreview.vue'
import RevisionPanel from './RevisionPanel.vue'
import ReviewPanel from './ReviewPanel.vue'
import DeliveryPanel from './DeliveryPanel.vue'
import SettlementPanel from './SettlementPanel.vue'
import EarlyClosurePanel from './EarlyClosurePanel.vue'

const route = useRoute()
const routeId = (value: unknown) => typeof value === 'string' && /^[1-9][0-9]{0,18}$/.test(value) ? value : undefined
const linkedWorkspace = routeId(route.query.workspace)
const sections = [
  { id: 'contract', label: '계약', icon: FileText },
  { id: 'change', label: '변경 요청', icon: Workflow },
  { id: 'delivery', label: '납품', icon: PackageCheck },
  { id: 'review', label: '검수', icon: FileCheck2 },
  { id: 'settlement', label: '정산', icon: Receipt },
  { id: 'documents', label: '자료', icon: Paperclip },
  { id: 'closure', label: '중도 종료', icon: FileCheck2 },
] as const
type Section = typeof sections[number]['id']
const section = ref<Section>('contract')

function linkedSection(): Section | undefined {
  if (routeId(route.query.request) || routeId(route.query.proposal)) return 'change'
  if (routeId(route.query.inspection) || routeId(route.query.help)) return 'review'
  if (routeId(route.query.payment) || route.query.section === 'completion' || route.query.section === 'feedback') return 'settlement'
  return sections.find(item => item.id === route.query.section)?.id
}

function phaseSection(phase?: string): Section {
  if (phase === 'CLOSED_EARLY') return 'closure'
  if (phase === 'DEVELOPING') return 'delivery'
  if (phase === 'REVIEWING') return 'review'
  if (phase === 'REVIEW_ACCEPTED' || phase === 'CLOSED_NORMAL') return 'settlement'
  return 'contract'
}
const projects = ref<Project[]>([])
const cursor = ref<string | null>(null)
const selectedId = ref('')
const linkedProject = computed(() => linkedWorkspace === selectedId.value)
const agreement = ref<Agreement | null>(null)
const pendingProposal = ref<Proposal | null>(null)
const description = ref('')
const laterRequests = ref<string[]>([])
const splitParts = computed(() => requestParts(description.value))
function splitRequest() {
  const [first, ...rest] = splitParts.value
  if (!first || !rest.length) return
  description.value = first
  laterRequests.value = rest
}
const requestTargets = ref<string[]>([])
const requestFormOpen = ref(false)
const request = ref<ChangeRequest | null>(null)
const busy = ref(false)
const error = ref('')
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
}
function projectClosedEarly(workspaceId: string) {
  if (selected.value?.workspaceId === workspaceId) selected.value.phase = 'CLOSED_EARLY'
  void refreshPhase()
}
function projectCompleted(workspaceId: string) {
  if (selected.value?.workspaceId === workspaceId) selected.value.phase = 'CLOSED_NORMAL'
}
const openedInspection = ref<string | null>(null)
function refreshReview(id: string | null) {
  void refreshPhase()
  openedInspection.value = id
  reviewRefresh.value++
  if (id) section.value = 'review'
}
let registerAttempt: { body: string; key: string } | null = null

const selected = computed(() => projects.value.find(project => project.workspaceId === selectedId.value))
const contracted = computed(() => projects.value.filter(project => project.currentRevisionId))
const auth = useAuthStore()
const canRequest = computed(() => canStartTrade(auth.member) && selected.value?.mySide === 'CLIENT' && selected.value.phase === 'DEVELOPING'
  && !selected.value.archived && !!agreement.value)

async function act(operation: () => Promise<void>) {
  busy.value = true
  error.value = ''
  try {
    await operation()
  } catch (cause) {
    const code = cause instanceof ApiError ? cause.code : ''
    error.value = ({
        STALE_REVISION: '계약이나 요청 내용이 바뀌었어요. 프로젝트를 다시 선택해 주세요.',
        POLICY_CHANGED: 'AI 이용 안내가 바뀌었어요. 프로젝트를 다시 선택해 주세요.',
        RESOURCE_NOT_FOUND: '이 계정으로 볼 수 있는 확정 계약을 선택해 주세요.',
    } as Record<string, string>)[code] ?? '요청을 처리하지 못했어요. 인터넷 연결과 접근 권한을 확인해 주세요.'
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
    if (!linkedWorkspace) return
    while (cursor.value && !projects.value.some(project => project.workspaceId === linkedWorkspace)) {
      await loadProjects(true)
    }
    if (projects.value.some(project => project.workspaceId === linkedWorkspace && project.currentRevisionId)) {
      selectedId.value = linkedWorkspace
    } else {
      throw new ApiError(404, 'RESOURCE_NOT_FOUND')
    }
  })
  if (selectedId.value) await selectProject()
})

function selectProject() {
  section.value = (linkedProject.value ? linkedSection() : undefined) ?? phaseSection(selected.value?.phase)
  return openProject()
}

function openProject() {
  openedInspection.value = linkedProject.value ? routeId(route.query.inspection) ?? null : null
  agreement.value = null
  pendingProposal.value = null
  request.value = null
  requestFormOpen.value = false
  laterRequests.value = []
  description.value = ''
  requestTargets.value = []
  registerAttempt = null
  if (!selectedId.value) return
  const id = selectedId.value
  return act(async () => {
    const [basis, workspace] = await Promise.all([currentAgreement(id), currentProject(id)])
    if (selectedId.value !== id || basis.workspaceId !== id) return
    if (selected.value) Object.assign(selected.value, { phase: workspace.phase, stateEpoch: workspace.stateEpoch, currentDeliveryId: workspace.currentDeliveryId })
    agreement.value = basis
  })
}

function toggleRequestForm() {
  requestFormOpen.value = !requestFormOpen.value
  if (!requestFormOpen.value) {
    laterRequests.value = []
    description.value = ''
    requestTargets.value = []
    registerAttempt = null
  }
}

function register() {
  return act(async () => {
    const basis = await currentAgreement(selectedId.value)
    const workspace = await currentProject(selectedId.value)
    if (basis.snapshotHash !== agreement.value?.snapshotHash) throw new ApiError(409, 'STALE_REVISION')
    const targets = [...requestTargets.value]
    const body = JSON.stringify([basis.revisionId, workspace.stateEpoch, description.value.trim(), targets])
    if (registerAttempt?.body !== body) registerAttempt = { body, key: crypto.randomUUID() }
    request.value = await registerRequest(selectedId.value, basis.revisionId, workspace.stateEpoch,
      description.value.trim(), registerAttempt.key, targets)
    description.value = laterRequests.value.shift() ?? ''
    requestFormOpen.value = !!description.value
    requestTargets.value = []
    registerAttempt = null
  })
}

</script>

<template>
  <div class="team-change">
    <RouterLink :to="{ name: 'my-projects' }" class="workspace-back"><ArrowLeft :size="17" aria-hidden="true" /> 내 프로젝트</RouterLink>
    <header class="page-head">
      <h1>{{ displayText(selected?.title ?? '프로젝트 작업 공간') }}</h1>
      <div v-if="selected" class="actions" aria-label="내 역할과 진행 상태">
        <span class="badge">내 역할 · {{ selected.mySide === 'CLIENT' ? '의뢰인' : '개발자' }}</span>
        <span class="badge" :data-state="selected.phase">{{ phaseName(selected.phase) }}</span>
      </div>
    </header>
    <p v-if="error" role="alert" class="error">{{ error }}</p>
    <p v-if="busy && !agreement" role="status">계약을 불러오는 중…</p>
    <div v-if="!linkedWorkspace" class="panel fields workspace-picker">
      <label>확정 계약이 있는 프로젝트
        <select v-model="selectedId" :disabled="busy" @change="selectProject">
          <option value="">프로젝트 선택</option>
          <option v-for="project in contracted" :key="project.workspaceId" :value="project.workspaceId">{{ displayText(project.title) }}</option>
        </select>
      </label>
      <button v-if="cursor" type="button" :disabled="busy" @click="act(() => loadProjects(true))">프로젝트 더 보기</button>
    </div>
    <p v-if="selected?.archived" class="message">
      <RouterLink :to="{ name: 'my-projects', query: { archive: 'only' } }" class="text-link">숨긴 프로젝트</RouterLink>{{
        selected.phase === 'CLOSED_NORMAL' ? ' 목록에 있어요.' : '에서 복구하면 작업을 이어갈 수 있어요.'
      }}
    </p>
    <template v-if="agreement && selected">
      <AgreementSummary :key="selectedId + ':' + agreement.revisionId" :agreement="agreement" :has-delivery="Boolean(selected.currentDeliveryId)" :proposal="section === 'change' ? pendingProposal : null" @delivery="section = 'delivery'" />
      <div class="workspace-layout">
      <nav class="section-switch workspace-switch" aria-label="프로젝트 단계">
        <button v-for="item in sections" :key="item.id" type="button" :aria-pressed="section === item.id"
          @click="section = item.id"><component :is="item.icon" :size="16" aria-hidden="true" /> {{ item.label }}</button>
      </nav>
      <div class="workspace-content">
      <template v-if="section === 'contract'">
        <section class="panel fields">
          <AgreementVersions :key="selectedId + ':' + agreement.revisionId" :workspace="selectedId"
            :current-id="agreement.revisionId" :busy="busy" @refresh="openProject" />
          <ContractPreview :proposal="agreement" current />
          <WorkspaceHistory :key="selectedId + ':' + agreement.revisionId + ':history'" :workspace="selectedId"
            :progress-revision="selected.mySide === 'DEVELOPER' && selected.phase === 'DEVELOPING' && !selected.archived ? agreement.revisionId : undefined" />
        </section>
      </template>
      <DocumentPanel v-else-if="section === 'documents'" :key="selectedId" scope="workspace" :target-id="selectedId" standalone
        :upload-disabled="selected.archived || ['NEGOTIATION_CLOSED', 'CLOSED_EARLY', 'CLOSED_NORMAL'].includes(selected.phase)" />
      <template v-else-if="section === 'change'">
        <section v-if="canRequest" class="change-request fields">
          <div class="change-request-head"><h2>{{ requestFormOpen ? '새 변경 요청' : '변경 요청' }}</h2>
            <button type="button" :class="requestFormOpen ? 'text-link' : 'primary'" :aria-expanded="requestFormOpen" :disabled="busy" @click="toggleRequestForm">{{ requestFormOpen ? '작성 취소' : '새 변경 요청' }}</button>
          </div>
          <form v-if="requestFormOpen" class="fields request-editor" @submit.prevent="register">
            <div class="request-copy">
              <div class="request-label"><label for="change-body">변경할 내용</label><HelpTip label="변경 요청">바꾸고 싶은 내용을 한 가지씩 적어 주세요. 관련된 계약 항목이 있으면 아래에서 골라 주세요.</HelpTip></div>
              <p v-if="laterRequests.length" role="status">이번 요청만 등록해요. 다음 요청 {{ laterRequests.length }}건은 아직 저장되지 않았어요.</p>
              <textarea :disabled="busy" id="change-body" v-model="description" placeholder="어떤 부분을 어떻게 바꾸고 싶으세요?" required maxlength="4000" rows="5"></textarea>
              <div v-if="laterRequests.length" class="fields">
                <strong>다음에 등록할 요청</strong>
                <ol><li v-for="(part,index) in laterRequests" :key="index">{{ part }}</li></ol>
                <button type="button" :disabled="busy" @click="description = [description, ...laterRequests].join('\n'); laterRequests = []">한 요청으로 합치기</button>
              </div>
              <button v-else-if="splitParts.length > 1" type="button" :disabled="busy" @click="splitRequest">문장별로 나눠서 요청하기</button>
            </div>
            <fieldset v-if="agreement.contract.items.length" :disabled="busy" class="target-picker">
              <legend>관련 계약 항목 (선택)</legend>
              <label v-for="item in agreement.contract.items" :key="item.requirementId" class="inline">
                <input v-model="requestTargets" type="checkbox" :value="item.requirementId"> {{ displayText(item.name ?? item.title) }}
              </label>
            </fieldset>
            <div class="request-submit"><span>{{ displayText(description.length.toLocaleString('ko-KR')) }} / 4,000자</span>
              <button class="primary" type="submit" :disabled="busy || !description.trim()">{{ laterRequests.length ? '이 요청 등록 후 다음 작성' : '변경 요청 등록' }}</button>
            </div>
          </form>
        </section>
        <RevisionPanel v-show="!requestFormOpen" :key="selectedId + ':' + agreement.revisionId + ':' + request?.workRequestId"
          :workspace="selectedId" :client="selected.mySide === 'CLIENT'" :agreement="agreement" :archived="selected.archived" :phase="selected.phase"
          :initial-request="request?.workRequestId ?? (linkedProject ? routeId(route.query.request) : undefined)"
          :initial-proposal="!request && linkedProject ? routeId(route.query.proposal) : undefined"
          @refresh="openProject" @pending-proposal="pendingProposal = $event" />
      </template>
      <template v-else-if="section === 'delivery'">
        <DeliveryPanel :key="selectedId + ':' + deliveryRefresh" :agreement="agreement" :workspace-id="selectedId"
                       :side="selected.mySide" :archived="selected.archived"
                       :show-delivery="linkedProject && route.query.section === 'delivery'" @review-changed="refreshReview" @delivery-changed="refreshPhase" />
        <button v-if="selected.phase === 'REVIEWING'" type="button" @click="section = 'review'">
          검수로 이동 <ArrowRight :size="15" aria-hidden="true" />
        </button>
      </template>
      <template v-else-if="section === 'review'">
        <button v-if="selected.mySide === 'CLIENT' && selected.phase === 'REVIEWING'" type="button" @click="section = 'delivery'">
          납품 자료 확인 <ArrowRight :size="15" aria-hidden="true" />
        </button>
        <ReviewPanel :key="selectedId + ':' + reviewRefresh" :workspace-id="selectedId"
                     :client="selected.mySide === 'CLIENT'" :archived="selected.archived" :initial-inspection="openedInspection"
                     :initial-help="linkedProject ? routeId(route.query.help) : undefined"
                     :show-current="!openedInspection"
                     @inspection-updated="reviewRefreshAfterDecision" />
        <button v-if="['REVIEW_ACCEPTED', 'CLOSED_NORMAL'].includes(selected.phase)" type="button" @click="section = 'settlement'">
          정산으로 이동 <ArrowRight :size="15" aria-hidden="true" />
        </button>
      </template>
      <EarlyClosurePanel v-else-if="section === 'closure'" :key="selectedId"
        :workspace-id="selectedId" :archived="selected.archived"
        :initial-proposal="linkedProject ? routeId(route.query.closure) : undefined" @closed="projectClosedEarly" />
      <SettlementPanel v-else :key="selectedId + ':' + settlementRefresh"
                       :workspace-id="selectedId" :agreement="agreement" :side="selected.mySide" :archived="selected.archived"
                       :initial-payment="linkedProject ? routeId(route.query.payment) : undefined"
                       :show-settlement="linkedProject && route.query.section === 'settlement'"
                       :show-completion="linkedProject && route.query.section === 'completion'"
                       :show-feedback="linkedProject && route.query.section === 'feedback'" @completed="projectCompleted" />
      </div></div>
    </template>
  </div>
</template>

<style scoped>
.team-change { overflow-wrap: anywhere; }
.workspace-back { display: inline-flex; align-items: center; gap: 6px; margin-bottom: 13px; color: var(--muted); font-weight: 650; }
.workspace-back:hover { color: var(--blue-dark); }
 .workspace-picker { max-width: 580px; }
.change-request-head { display: flex; align-items: center; justify-content: space-between; gap: 14px; flex-wrap: wrap; }
.change-request-head h2 { margin: 0; }
.change-request { padding-block: 13px; }
.full-contract[open] > summary { margin-bottom: 14px; }


.workspace-picker button, .change-request button { justify-self: start; }
.team-app .workspace-content .request-editor { grid-template-columns:minmax(0,1fr); gap:24px; }
.request-copy { display:grid; gap:14px; align-content:start; }
.request-copy textarea { min-height:180px; line-height:1.7; }
.team-app .workspace-content .request-editor .target-picker { display:grid; align-content:start; min-width:0; padding:0; margin:0; gap:12px; border:0; }
.team-app .request-editor .target-picker label { margin:0; padding:12px 14px; line-height:1.6; overflow-wrap:anywhere; }
.request-submit { grid-column:1/-1; display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:12px; border-top:1px solid var(--border); padding-top:20px; font-size:14px; color:var(--muted); }
@media(min-width:960px) { .team-app .workspace-content .request-editor:has(.target-picker) { grid-template-columns:minmax(0,1.7fr) minmax(0,1fr); } }
</style>

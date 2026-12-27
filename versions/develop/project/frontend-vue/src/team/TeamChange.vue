<script setup lang="ts">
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
const canRequest = computed(() => selected.value?.mySide === 'CLIENT' && selected.value.phase === 'DEVELOPING'
  && !selected.value.archived && !!agreement.value)

async function act(operation: () => Promise<void>) {
  busy.value = true
  error.value = ''
  try {
    await operation()
  } catch (cause) {
    const code = cause instanceof ApiError ? cause.code : ''
    error.value = ({
        STALE_REVISION: '계약이나 요청이 갱신되었습니다. 프로젝트를 다시 선택해 주세요.',
        POLICY_CHANGED: 'AI 이용 안내가 변경되었습니다. 프로젝트를 다시 선택해 주세요.',
        RESOURCE_NOT_FOUND: '현재 계정에서 접근할 수 있는 확정 계약을 확인해 주세요.',
    } as Record<string, string>)[code] ?? '요청을 완료하지 못했습니다. 연결과 권한을 확인해 주세요.'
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
    requestFormOpen.value = false
    description.value = ''
    requestTargets.value = []
    registerAttempt = null
  })
}

</script>

<template>
  <div class="team-change">
    <RouterLink :to="{ name: 'my-projects' }" class="workspace-back"><ArrowLeft :size="17" aria-hidden="true" /> 내 프로젝트</RouterLink>
    <header class="page-head">
      <h1>{{ selected?.title ?? '프로젝트 작업 공간' }}</h1>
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
          <option v-for="project in contracted" :key="project.workspaceId" :value="project.workspaceId">{{ project.title }}</option>
        </select>
      </label>
      <button v-if="cursor" type="button" :disabled="busy" @click="act(() => loadProjects(true))">프로젝트 더 보기</button>
    </div>
    <p v-if="selected?.archived" class="message">
      <RouterLink :to="{ name: 'my-projects', query: { archive: 'only' } }" class="text-link">보관함</RouterLink>{{
        selected.phase === 'CLOSED_NORMAL' ? '에 보관된 프로젝트예요.' : '에서 복구하면 작업을 이어갈 수 있어요.'
      }}
    </p>
    <template v-if="agreement && selected">
      <AgreementSummary :key="selectedId + ':' + agreement.revisionId" :agreement="agreement" :has-delivery="Boolean(selected.currentDeliveryId)" :proposal="section === 'change' ? pendingProposal : null" @delivery="section = 'delivery'" />
      <nav class="section-switch workspace-switch" aria-label="프로젝트 단계">
        <button v-for="item in sections" :key="item.id" type="button" :aria-pressed="section === item.id"
          @click="section = item.id"><component :is="item.icon" :size="16" aria-hidden="true" /> {{ item.label }}</button>
      </nav>
      <template v-if="section === 'contract'">
        <section class="panel fields">
          <AgreementVersions :key="selectedId + ':' + agreement.revisionId" :workspace="selectedId"
            :current-id="agreement.revisionId" :busy="busy" @refresh="openProject" />
          <details class="full-contract"><summary>현재 확정 계약 v{{ agreement.versionNo }} 전체 내용 보기</summary>
            <ContractPreview :proposal="agreement" current />
          </details>
          <div class="actions">
            <RouterLink :to="{ name: 'contract-copy', params: { workspaceId: selectedId, version: agreement.versionNo } }" class="button-link">
              계약 사본 보기
            </RouterLink>
          </div>
          <WorkspaceHistory :key="selectedId + ':' + agreement.revisionId + ':history'" :workspace="selectedId"
            :progress-revision="selected.mySide === 'DEVELOPER' && selected.phase === 'DEVELOPING' && !selected.archived ? agreement.revisionId : undefined" />
        </section>
      </template>
      <DocumentPanel v-else-if="section === 'documents'" :key="selectedId" scope="workspace" :target-id="selectedId" standalone
        :upload-disabled="selected.archived || ['NEGOTIATION_CLOSED', 'CLOSED_EARLY', 'CLOSED_NORMAL'].includes(selected.phase)" />
      <template v-else-if="section === 'change'">
        <section v-if="canRequest" class="change-request panel fields">
          <div class="change-request-head"><h2>변경 요청</h2>
            <button type="button" class="primary" :aria-expanded="requestFormOpen" :disabled="busy" @click="toggleRequestForm">{{ requestFormOpen ? '작성 취소' : '새 변경 요청' }}</button>
          </div>
          <form v-if="requestFormOpen" class="fields" @submit.prevent="register">
            <label>요청 내용<textarea v-model="description" required maxlength="4000" rows="4"></textarea></label>
            <p class="muted">질문, 보완, 변경이 섞여 있으면 요청을 나눠 작성해 주세요.</p>
            <fieldset v-if="agreement.contract.items.length" class="fields">
              <legend>관련 계약 항목 (선택)</legend>
              <label v-for="item in agreement.contract.items" :key="item.requirementId" class="inline">
                <input v-model="requestTargets" type="checkbox" :value="item.requirementId"> {{ item.name ?? item.title }}
              </label>
            </fieldset>
            <button class="primary" type="submit" :disabled="busy || !description.trim()">변경 요청 등록</button>
          </form>
        </section>
        <RevisionPanel :key="selectedId + ':' + agreement.revisionId + ':' + request?.workRequestId"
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
          납품 자료 접근 확인 <ArrowRight :size="15" aria-hidden="true" />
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
</style>

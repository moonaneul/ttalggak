<script setup lang="ts">
import { ExternalLink, PackageCheck } from 'lucide-vue-next'
import { computed, nextTick, onMounted, ref } from 'vue'
import { advanceDelivery, ApiError, createDelivery, currentProject, getDelivery, listDeliveries, listInspections } from './change-api'
import type { Agreement, Delivery, DeliveryCheckInput, DeliveryInput, Inspection } from './change-api'
import DeliveryCheckDetails from './DeliveryCheckDetails.vue'
import { developerCheckLabels as checkLabels } from './contract-format'

const props = defineProps<{ workspaceId: string; agreement: Agreement; side: string; archived: boolean; showDelivery?: boolean }>()
const emit = defineEmits<{ reviewChanged: [inspectionId: string | null]; deliveryChanged: [] }>()
const panel = ref<HTMLElement>()
const state = ref<Awaited<ReturnType<typeof currentProject>> | null>(null)
const rows = ref<Delivery[]>([])
const cursor = ref<string | null>(null)
const active = ref<Delivery | null>(null)
const inspection = ref<Inspection | null>(null)
const busy = ref(false)
const ready = ref(false)
const error = ref('')
const message = ref('')
type DeliveryForm = Omit<DeliveryInput, 'checks'> & {
  checks: (DeliveryCheckInput & { verification: NonNullable<DeliveryCheckInput['verification']> })[]
}
const form = ref<DeliveryForm | null>(null)
const confirmed = ref(false)
let attempt: { signature: string; key: string } | undefined

const draft = computed(() => rows.value.find(row => row.status === 'DRAFT' && row.basisCurrent))
const developing = computed(() => ready.value && !props.archived && state.value?.phase === 'DEVELOPING'
  && state.value.currentRevisionId === props.agreement.revisionId)
const canCreate = computed(() => developing.value && props.side === 'DEVELOPER' && !!props.agreement.contract.criteria.length
  && (!active.value || (active.value.basisCurrent && (!inspection.value || inspection.value.status === 'CHANGES_REQUESTED'))))
const canOpenReview = computed(() => developing.value && props.side === 'DEVELOPER' && active.value?.basisCurrent && !inspection.value)
const reviewBlock = computed(() => {
  const delivery = active.value
  if (!delivery) return ''
  if (!delivery.artifacts.length) return '납품 증빙을 등록해 주세요.'
  const required = props.agreement.contract.criteria.filter(criterion => criterion.isRequired)
  if (!required.length) return '계약에 필수 검수 항목이 없어요. 계약의 검수 기준을 확인해 주세요.'
  if (required.some(criterion => !delivery.checks.some(
    check => check.criterionId === criterion.id && check.result === 'PASS' && check.evidence.trim(),
  ))) return '필수 항목마다 자체 확인 결과를 ‘정상’으로 기록하고 관찰 결과를 적은 납품본을 제출해야 검수를 요청할 수 있어요.'
  return ''
})
const canRequest = computed(() => canOpenReview.value && !reviewBlock.value)
const canConfirm = computed(() => ready.value && !props.archived && props.side === 'CLIENT' && active.value?.basisCurrent
  && !active.value.accessConfirmedAt && ['DEVELOPING', 'REVIEWING'].includes(state.value?.phase ?? ''))

function criterionName(id: string) {
  const criterion = props.agreement.contract.criteria.find(item => item.id === id)
  const item = props.agreement.contract.items.find(item => item.requirementId === criterion?.requirementId)
  return item?.name || item?.title || '검수 기준 ' + id
}

function displayDate(value: string) {
  return new Intl.DateTimeFormat('ko-KR', { dateStyle: 'medium', timeStyle: 'short', timeZone: 'Asia/Seoul' }).format(new Date(value))
}

async function load() {
  ready.value = false
  const [workspace, deliveryPage] = await Promise.all([currentProject(props.workspaceId), listDeliveries(props.workspaceId)])
  const delivery = workspace.currentDeliveryId ? await getDelivery(workspace.currentDeliveryId) : null
  let currentInspection: Inspection | null = null
  if (delivery) {
    let next: string | undefined
    do {
      const page = await listInspections(props.workspaceId, next)
      currentInspection = page.items.find(item => item.deliveryId === delivery.deliveryId) ?? null
      next = page.nextCursor ?? undefined
    } while (next && !currentInspection)
  }
  // A prior response can belong to an older basis when another tab changes the project.
  if (delivery && workspace.stateEpoch !== delivery.stateEpoch || currentInspection && currentInspection.stateEpoch !== workspace.stateEpoch) {
    throw new ApiError(409, 'STALE_REVISION')
  }
  state.value = workspace
  rows.value = deliveryPage.items
  cursor.value = deliveryPage.nextCursor
  active.value = delivery
  inspection.value = currentInspection
  ready.value = true
}

async function run(operation: () => Promise<void>) {
  if (busy.value) return
  busy.value = true
  error.value = message.value = ''
  try { await operation() }
  catch (cause) {
    const code = cause instanceof ApiError ? cause.code : ''
    if (['STALE_REVISION', 'DELIVERY_BASIS_INVALID', 'IDEMPOTENCY_CONFLICT', 'IDEMPOTENCY_EXPIRED'].includes(code)) {
      ready.value = false
    }
    error.value = ({
      STALE_REVISION: '계약 또는 납품 상태가 바뀌었어요. 최신 상태를 확인한 뒤 다시 진행해 주세요.',
      REVIEW_NOT_READY: '필수 자체 확인과 납품 증빙을 확인한 뒤 검수를 요청해 주세요.',
      DELIVERY_BASIS_INVALID: '저장된 납품본과 증빙 정보를 확인할 수 없어요.',
      IDEMPOTENCY_EXPIRED: '저장된 요청 결과를 확인하려면 납품 정보를 다시 조회해 주세요.',
      VALIDATION_FAILED: '증빙 링크와 검수 기준별 확인 내용을 확인해 주세요.',
      STATE_CONFLICT: '현재 상태에서는 이 작업을 할 수 없어요. 납품 정보를 다시 조회해 주세요.',
    } as Record<string, string>)[code] ?? '납품 요청을 완료하지 못했어요. 현재 상태를 확인하거나 다시 시도해 주세요.'
  } finally { busy.value = false }
}

onMounted(async () => {
  await run(load)
  if (props.showDelivery) {
    await nextTick()
    panel.value?.focus()
  }
})

function commandKey(action: string, payload: unknown) {
  const signature = JSON.stringify([action, payload])
  if (attempt?.signature !== signature) attempt = { signature, key: crypto.randomUUID() }
  return attempt.key
}

function startForm() {
  if (!canCreate.value || !state.value) return
  const previous = active.value
  const fixes = inspection.value?.correctionRequests ?? previous?.corrections ?? []
  form.value = {
    revisionId: props.agreement.revisionId, expectedEpoch: state.value.stateEpoch,
    previousDeliveryId: previous?.deliveryId ?? null, releaseRef: '', notes: '',
    artifacts: [{ label: '', url: '' }],
    checks: props.agreement.contract.criteria.map(item => ({
      criterionId: item.id, result: 'NOT_RUN', evidence: '',
      verification: { testEnvironment: '', testInput: '', evidenceArtifactIndices: [] },
    })),
    corrections: fixes.map(({ criterionId, workRequestId }) => ({
      criterionId, workRequestId, correctionText: '', verificationText: '', evidenceArtifactIndex: null,
    })),
  }
  confirmed.value = false
}

function dropArtifact(index: number) {
  const input = form.value
  if (!input) return
  input.artifacts.splice(index, 1)
  for (const check of input.checks) {
    check.verification.evidenceArtifactIndices = check.verification.evidenceArtifactIndices
      .filter(assigned => assigned !== index)
      .map(assigned => assigned > index ? assigned - 1 : assigned)
  }
  for (const correction of input.corrections) {
    const assigned = correction.evidenceArtifactIndex
    if (assigned === index) correction.evidenceArtifactIndex = null
    else if (assigned !== null && assigned > index) correction.evidenceArtifactIndex = assigned - 1
  }
}

function create() {
  const input = form.value
  if (!input || !canCreate.value) return
  return run(async () => {
    // The draft retains the basis on which the user wrote it. Never silently update a stale epoch.
    const body = {
      ...input, releaseRef: input.releaseRef.trim(), notes: input.notes.trim(),
      artifacts: input.artifacts.map(item => ({ label: item.label.trim(), url: item.url.trim() })),
      checks: input.checks.map(check => ({
        criterionId: check.criterionId, result: check.result, evidence: check.evidence.trim(),
        verification: check.result === 'NOT_RUN' ? undefined : {
          testEnvironment: check.verification.testEnvironment.trim(),
          testInput: check.verification.testInput.trim(),
          evidenceArtifactIndices: check.verification.evidenceArtifactIndices,
        },
      })),
    }
    await createDelivery(props.workspaceId, body, commandKey('draft', body))
    form.value = null
    attempt = undefined
    await load()
    message.value = '제출 전 초안을 저장했어요.'
  })
}

function deliver(action: 'submit' | 'request-review' | 'access-confirmation', row: Delivery) {
  return run(async () => {
    const key = commandKey(action, [row.deliveryId, row.stateEpoch, row.deliveryHash])
    if (action === 'request-review') {
      const result = await advanceDelivery(row, action, key)
      emit('reviewChanged', result.inspectionId)
    } else {
      await advanceDelivery(row, action, key)
      if (action === 'access-confirmation') emit('reviewChanged', inspection.value?.inspectionId ?? null)
      else emit('deliveryChanged')
    }
    confirmed.value = false
    attempt = undefined
    await load()
    message.value = { submit: '납품본을 제출했어요.', 'request-review': '의뢰인에게 검수를 요청했어요.',
      'access-confirmation': '납품본 접근 확인을 기록했어요.' }[action]
  })
}
</script>

<template>
  <section ref="panel" class="delivery fields" aria-labelledby="delivery-title" tabindex="-1">
    <div class="section-heading">
      <h2 id="delivery-title">납품과 재납품</h2>
      <button v-if="!busy && (error || ready)" type="button" @click="run(load)">새로고침</button>
    </div>
    <p v-if="busy" role="status">납품 정보를 확인하는 중…</p>
    <p v-if="error" role="alert" class="error">{{ error }}</p>
    <p v-if="message" role="status" class="message">{{ message }}</p>
    <p v-if="ready && state?.currentRevisionId !== agreement.revisionId" class="message">계약 내용이 갱신됐어요. 프로젝트를 다시 열어 주세요.</p>

    <section v-if="active" class="delivery-current fields">
      <div class="section-heading">
        <h3>현재 납품본 {{ active.deliveryNo }}차</h3>
        <span v-if="active.accessConfirmedAt" class="badge" data-state="COMPLETE">접근 확인 완료</span>
      </div>
      <dl class="facts">
        <div><dt>릴리스</dt><dd>{{ active.releaseRef }}</dd></div>
        <div v-if="active.submittedAt"><dt>제출 (한국 시간)</dt><dd>{{ displayDate(active.submittedAt) }}</dd></div>
        <div v-if="active.accessConfirmedAt"><dt>접근 확인 (한국 시간)</dt><dd>{{ displayDate(active.accessConfirmedAt) }}</dd></div>
      </dl>
      <p class="delivery-notes">{{ active.notes }}</p>
      <ul class="delivery-links" aria-label="현재 납품 증빙">
        <li v-for="artifact in active.artifacts" :key="artifact.artifactId">
          <a v-if="/^https?:\/\//i.test(artifact.url)" class="button-link" :href="artifact.url" target="_blank" rel="noopener noreferrer">
            {{ artifact.label }} <ExternalLink :size="15" aria-hidden="true" />
          </a>
          <span v-else>{{ artifact.label }}</span>
        </li>
      </ul>
      <details v-if="active.checks.length">
        <summary>항목별 자체 확인</summary>
        <ul><li v-for="check in active.checks" :key="check.criterionId">
          {{ criterionName(check.criterionId) }} — {{ checkLabels[check.result] }} {{ check.evidence }}
          <DeliveryCheckDetails v-if="check.verification" :verification="check.verification" :artifacts="active.artifacts" />
        </li></ul>
      </details>
      <template v-if="canConfirm">
        <p class="muted">먼저 납품 링크가 열리는지 확인한 뒤 기록해 주세요. 접근 확인과 검수 합격은 별도 단계예요.</p>
        <button class="primary" type="button" :disabled="busy" @click="deliver('access-confirmation', active)">납품본 접근 확인 기록</button>
      </template>
      <p v-if="canOpenReview && reviewBlock" class="muted">{{ reviewBlock }}</p>
      <p v-if="canRequest && (form || draft)" class="muted">{{ form ? '작성 중인 초안을 닫거나 저장한 뒤 납품본을 제출해 주세요.' : '저장한 초안을 제출한 뒤 검수를 요청할 수 있어요.' }}</p>
      <button v-if="canRequest" class="primary" type="button" :disabled="busy || !!form || !!draft"
              @click="deliver('request-review', active)">의뢰인에게 검수 요청</button>
    </section>
    <div v-else-if="ready && !draft && !canCreate" class="empty">
      <PackageCheck :size="26" aria-hidden="true" /><p>아직 제출된 납품본이 없어요.</p>
    </div>

    <section v-if="draft && !form" class="fields">
      <h3>제출 전 초안 {{ draft.deliveryNo }}차</h3>
      <p>릴리스 {{ draft.releaseRef }}</p>
      <p class="delivery-notes">{{ draft.notes }}</p>
      <p v-for="artifact in draft.artifacts" :key="artifact.artifactId">{{ artifact.label }} — {{ artifact.url }}</p>
      <details>
        <summary>자체 확인과 수정 내역</summary>
        <ul><li v-for="check in draft.checks" :key="check.criterionId">
          {{ criterionName(check.criterionId) }} — {{ checkLabels[check.result] }} {{ check.evidence }}
          <DeliveryCheckDetails v-if="check.verification" :verification="check.verification" :artifacts="draft.artifacts" />
        </li></ul>
        <ul v-if="draft.corrections.length"><li v-for="fix in draft.corrections" :key="fix.workRequestId">
          {{ criterionName(fix.criterionId) }} — {{ fix.correctionText }} / {{ fix.verificationText }}
        </li></ul>
      </details>
      <template v-if="canCreate">
        <label class="inline"><input v-model="confirmed" type="checkbox" :disabled="busy"> 이 초안의 내용과 증빙 링크를 의뢰인에게 제출합니다.</label>
        <button type="button" :disabled="busy || !confirmed" @click="deliver('submit', draft)">납품본 제출</button>
      </template>
    </section>

    <button v-if="canCreate && !form" :class="{ primary: !draft && !canRequest }" type="button" :disabled="busy" @click="startForm">
      {{ draft ? '새 초안 작성' : active ? (inspection ? '재납품 작성' : '교체 납품 작성') : '첫 납품 작성' }}
    </button>

    <form v-if="form" class="fields" @submit.prevent="create">
      <h3>{{ form.previousDeliveryId ? '새 차수 납품 초안' : '첫 납품 초안' }}</h3>
      <fieldset :disabled="busy || !canCreate || state?.stateEpoch !== form.expectedEpoch" class="fields">
        <label>릴리스 또는 빌드 식별자<input placeholder="예) 예약 사이트 v1.2.0" v-model="form.releaseRef" required maxlength="120"></label>
        <label>제출 안내<textarea placeholder="납품 링크에서 무엇을 어떻게 확인하면 되는지 적어 주세요." v-model="form.notes" required maxlength="2000" rows="3"></textarea></label>
        <p>납품 링크에는 비밀번호나 접근 토큰을 넣지 마세요.</p>
        <fieldset v-for="(artifact, index) in form.artifacts" :key="index" class="fields">
          <legend>증빙 {{ index + 1 }}</legend>
          <label>증빙 이름<input v-model="artifact.label" required maxlength="160"></label>
          <label>증빙 주소<input v-model="artifact.url" type="url" required maxlength="1000"></label>
          <button v-if="form.artifacts.length > 1" type="button" @click="dropArtifact(index)">이 증빙 제거</button>
        </fieldset>
        <button type="button" :disabled="form.artifacts.length === 20" @click="form.artifacts.push({ label: '', url: '' })">증빙 추가</button>
        <h4>개발자 자체 확인</h4>
        <fieldset v-for="(check, index) in form.checks" :key="check.criterionId" class="fields">
          <legend>{{ criterionName(check.criterionId) }}</legend>
          <p class="preserve"><strong>예상 결과</strong> {{ agreement.contract.criteria[index]?.expectedResult }}</p>
          <label>자체 확인 결과<select v-model="check.result"><option v-for="(label, key) in checkLabels" :key="key" :value="key">{{ label }}</option></select></label>
          <template v-if="check.result !== 'NOT_RUN'">
            <label>시험 환경<textarea v-model="check.verification.testEnvironment" required maxlength="1000" rows="2"></textarea></label>
            <label>시험 입력<textarea v-model="check.verification.testInput" required maxlength="2000" rows="2"></textarea></label>
          </template>
          <label>{{ check.result === 'NOT_RUN' ? '미실행 사유' : '관찰 결과' }}
            <textarea v-model="check.evidence" required maxlength="2000" rows="2"></textarea>
          </label>
          <fieldset v-if="check.result !== 'NOT_RUN'" class="fields">
            <legend>항목에 연결할 증빙 (선택)</legend>
            <label v-for="(artifact, evidenceIndex) in form.artifacts" :key="evidenceIndex" class="inline">
              <input v-model="check.verification.evidenceArtifactIndices" type="checkbox" :value="evidenceIndex">
              {{ artifact.label || '증빙 ' + (evidenceIndex + 1) }}
            </label>
          </fieldset>
        </fieldset>
        <fieldset v-for="fix in form.corrections" :key="fix.workRequestId" class="fields">
          <legend>수정 요청 {{ fix.workRequestId }} — {{ criterionName(fix.criterionId) }}</legend>
          <p v-if="inspection?.criteria.find(item => item.criterionId === fix.criterionId)?.actualResult">
            이전 검수 내용 {{ inspection.criteria.find(item => item.criterionId === fix.criterionId)?.actualResult }}
          </p>
          <label>수정 내용<textarea v-model="fix.correctionText" required maxlength="2000" rows="2"></textarea></label>
          <label>수정 후 확인 결과<textarea v-model="fix.verificationText" required maxlength="2000" rows="2"></textarea></label>
          <label>연결 증빙<select v-model="fix.evidenceArtifactIndex">
            <option :value="null">선택 안 함</option>
            <option v-for="(artifact, index) in form.artifacts" :key="index" :value="index">{{ artifact.label || '증빙 ' + (index + 1) }}</option>
          </select></label>
        </fieldset>
        <button type="submit">제출 전 초안 저장</button>
      </fieldset>
      <p v-if="ready && state?.stateEpoch !== form.expectedEpoch">작성 중 납품 기준이 바뀌었어요. 현재 내용을 확인하고 새 초안으로 작성해 주세요.</p>
      <button type="button" :disabled="busy" @click="form = null">초안 작성 닫기</button>
    </form>

    <details v-if="rows.length" class="fields">
      <summary>납품 이력</summary>
      <article v-for="row in rows" :key="row.deliveryId" class="fields">
        <strong>{{ row.deliveryNo }}차 · {{ row.status === 'DRAFT' ? '초안' : '제출됨' }} · {{ row.releaseRef }}</strong>
        <p class="delivery-notes">{{ row.notes }}</p>
        <ul v-if="row.artifacts.length"><li v-for="artifact in row.artifacts" :key="artifact.artifactId">
          <a v-if="/^https?:\/\//i.test(artifact.url)" :href="artifact.url" target="_blank" rel="noopener noreferrer">{{ artifact.label }}</a>
          <span v-else>{{ artifact.label }}</span>
        </li></ul>
        <details v-if="row.checks.length">
          <summary>항목별 자체 확인 기록</summary>
          <ul><li v-for="check in row.checks" :key="check.criterionId">
            {{ criterionName(check.criterionId) }} — {{ checkLabels[check.result] }} {{ check.evidence }}
            <DeliveryCheckDetails v-if="check.verification" :verification="check.verification" :artifacts="row.artifacts" />
          </li></ul>
        </details>
        <p v-if="row.submittedAt">제출 {{ displayDate(row.submittedAt) }} (한국 시간)</p>
      </article>
      <button v-if="cursor" type="button" :disabled="busy" @click="run(async () => {
        const page = await listDeliveries(workspaceId, cursor ?? undefined)
        rows.push(...page.items)
        cursor = page.nextCursor
      })">납품 이력 더 보기</button>
    </details>
  </section>
</template>

<style scoped>
.delivery { margin-top: 1rem; padding: clamp(1rem, 3vw, 1.6rem); border: 1px solid var(--border); border-radius: 1rem; background: var(--paper); }
.fields, label { display: grid; gap: .7rem; }
.inline { display: flex; align-items: center; gap: .45rem; }
fieldset { min-width: 0; border: 1px solid var(--border); border-radius: .45rem; padding: .65rem; }
input:not([type=checkbox]), textarea, select { width: 100%; font: inherit; padding: .5rem; border-radius: .4rem; border: 1px solid var(--border); }
button { justify-self: start; border: 0; border-radius: .45rem; padding: .6rem .85rem; background: var(--blue); color: white; }
button:disabled { opacity: .55; }
.delivery p, .delivery h2, .delivery h3, .delivery h4 { margin: 0; }
article { padding: .75rem 0; border-bottom: 1px solid var(--border); }
.delivery-notes { white-space: pre-wrap; }
.delivery-current { padding-block: 12px; }
.delivery-links { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; padding: 0; margin: 0; list-style: none; }
</style>

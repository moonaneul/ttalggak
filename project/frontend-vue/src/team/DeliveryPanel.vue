<script setup lang="ts">
import { displayText } from "./display-label"
import { ExternalLink, PackageCheck } from 'lucide-vue-next'
import { computed, nextTick, onMounted, ref } from 'vue'
import { advanceDelivery, ApiError, createDelivery, currentProject, getDelivery, listDeliveries, listInspections } from './change-api'
import type { Agreement, Delivery, Inspection } from './change-api'
import { editDeliveryDraft, type DeliveryForm } from './delivery-draft'
import HelpTip from './HelpTip.vue'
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
  if (!required.length || required.some(criterion => !delivery.checks.some(
    check => check.criterionId === criterion.id && check.result === 'PASS' && check.evidence.trim(),
  ))) return '필수 항목이 모두 정상인지 확인한 뒤 검수를 요청해 주세요.'
  return ''
})
const canRequest = computed(() => canOpenReview.value && !reviewBlock.value)
const canConfirm = computed(() => ready.value && !props.archived && props.side === 'CLIENT' && active.value?.basisCurrent
  && !active.value.accessConfirmedAt && ['DEVELOPING', 'REVIEWING'].includes(state.value?.phase ?? ''))

function criterionName(id: string) {
  const criterion = props.agreement.contract.criteria.find(item => item.id === id)
  const item = props.agreement.contract.items.find(item => item.requirementId === criterion?.requirementId)
  return item?.name || item?.title || criterion?.method || '검수 항목'
}

function displayDate(value: string) {
  return new Intl.DateTimeFormat('ko-KR', { dateStyle: 'medium', timeStyle: 'short', timeZone: 'Asia/Seoul' }).format(new Date(value))
}

async function load() {
  // A refresh can replace the draft with one saved in another tab.
  confirmed.value = false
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
      STALE_REVISION: '계약이나 납품 상태가 바뀌었어요. 달라진 내용을 확인한 뒤 다시 시도해 주세요.',
      REVIEW_NOT_READY: '필수 항목을 직접 확인하고 납품 증빙을 등록한 뒤 검수를 요청해 주세요.',
      DELIVERY_BASIS_INVALID: '저장된 납품본과 증빙 정보를 확인할 수 없어요.',
      IDEMPOTENCY_EXPIRED: '처리 결과를 보려면 납품 정보를 다시 불러와 주세요.',
      VALIDATION_FAILED: '증빙 링크와 각 검수 항목에 적은 내용을 살펴봐 주세요.',
      STATE_CONFLICT: '지금은 이 작업을 할 수 없어요. 납품 정보를 다시 불러와 주세요.',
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

function editDraft() {
  const source = draft.value
  if (!source || !canCreate.value || busy.value) return
  error.value = message.value = ''
  confirmed.value = false
  if (source.revisionId === props.agreement.revisionId && source.stateEpoch === state.value?.stateEpoch) {
    form.value = editDeliveryDraft(source, props.agreement.contract.criteria.map(c => c.id))
  }
  if (!form.value) error.value = '초안의 계약 기준이나 증빙을 확인할 수 없어요. 납품 정보를 다시 불러와 주세요.'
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
    const editing = !!draft.value
    await createDelivery(props.workspaceId, body, commandKey('draft', body))
    form.value = null
    attempt = undefined
    await load()
    message.value = editing ? '수정한 초안을 저장했어요. 확인 후 제출해 주세요.' : '제출 전 초안을 저장했어요.'
  })
}

function deliver(action: 'submit' | 'request-review' | 'access-confirmation', row: Delivery) {
  if (action === 'submit' && (!confirmed.value || draft.value !== row || !canCreate.value)) return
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
      'access-confirmation': '납품 자료를 열 수 있다고 확인했어요.' }[action]
  })
}
const priorDeliveries = computed(() => rows.value.filter(row => row.deliveryId !== active.value?.deliveryId && row.deliveryId !== draft.value?.deliveryId))
</script>

<template>
  <section ref="panel" class="delivery fields" aria-labelledby="delivery-title" tabindex="-1">
    <div class="section-heading">
      <h2 id="delivery-title">{{ form ? (form.previousDeliveryId ? '수정 후 재납품' : '납품 등록') : '납품 관리' }}</h2>
      <button v-if="!busy && (error || ready)" type="button" @click="run(load)">새로고침</button>
    </div>
    <p v-if="busy" role="status">납품 정보를 확인하는 중…</p>
    <p v-if="error" role="alert" class="error">{{ error }}</p>
    <p v-if="message" role="status" class="message">{{ message }}</p>
    <p v-if="ready && state?.currentRevisionId !== agreement.revisionId" class="message">계약 내용이 바뀌었어요. 프로젝트를 다시 열어 주세요.</p>

    <section v-if="active && !form" class="delivery-current fields">
      <div class="section-heading">
        <h3>납품본 #{{ active.deliveryNo }}</h3>
        <span v-if="active.accessConfirmedAt" class="badge" data-state="COMPLETE">열람 확인 완료</span>
      </div>
      <dl class="facts">
        <div><dt>제출 버전</dt><dd>{{ displayText(active.releaseRef) }}</dd></div>
        <div v-if="active.submittedAt"><dt>제출 일시</dt><dd>{{ displayDate(active.submittedAt) }}</dd></div>
        <div v-if="active.accessConfirmedAt"><dt>자료 열람 확인</dt><dd>{{ displayDate(active.accessConfirmedAt) }}</dd></div>
      </dl>
      <div class="info-block"><strong>납품 내용</strong>{{ displayText(active.notes) }}</div>
      <h4 class="delivery-files">제출한 작업물</h4>
      <ul class="delivery-links" aria-label="현재 납품 증빙">
        <li v-for="artifact in active.artifacts" :key="artifact.artifactId">
          <a v-if="/^https?:\/\//i.test(artifact.url)" class="button-link" :href="artifact.url" target="_blank" rel="noopener noreferrer">
            {{ displayText(artifact.label) }} <ExternalLink :size="15" aria-hidden="true" />
          </a>
          <span v-else>{{ displayText(artifact.label) }}</span>
        </li>
      </ul>
      <section class="delivery-checklist" v-if="active.checks.length">
        <h4>개발자 확인 결과</h4>
        <ul><li v-for="check in active.checks" :key="check.criterionId">
          <div class="workflow-bar"><strong>{{ criterionName(check.criterionId) }}</strong>
          <span class="badge" :data-state="check.result === 'PASS' ? 'COMPLETE' : check.result === 'FAIL' ? 'CANCELED' : 'PENDING'">{{ checkLabels[check.result] }}</span></div>
          <p v-if="check.evidence">{{ displayText(check.evidence) }}</p>
          <DeliveryCheckDetails v-if="check.verification" :verification="check.verification" :artifacts="active.artifacts" />
        </li></ul>
      </section>
      <template v-if="canConfirm">
        <p class="access-note">링크가 열리는지 확인한 기록만 남아요. 검수 합격은 항목별로 확인한 뒤 따로 결정해요.<span v-if="agreement.contract.scheduleAndReview.reviewStartRule === 'ACCESS_CONFIRMED'"> 이 계약은 열람 확인일부터 검수 기간이 시작돼요.</span></p>
        <button class="primary" type="button" :disabled="busy" @click="deliver('access-confirmation', active)">납품 링크를 열어 확인했어요</button>
      </template>
      <p v-if="canOpenReview && reviewBlock" class="muted">{{ reviewBlock }}</p>
      <button v-if="canRequest" class="primary" type="button" :disabled="busy || !!form || !!draft"
              @click="deliver('request-review', active)">의뢰인에게 검수 요청</button>
    </section>
    <div v-else-if="ready && !draft && !canCreate" class="empty">
      <PackageCheck :size="26" aria-hidden="true" /><p>아직 제출된 납품본이 없어요.</p>
    </div>

    <section v-if="draft && !form" class="task-stage">
      <div class="workflow-bar"><h3><HelpTip label="납품 초안 버전"><template #anchor>납품 초안</template>수정 내용을 저장하면 새 초안이 만들어져요. 이전 초안은 기록에 남고 최신 초안만 제출할 수 있어요.</HelpTip></h3><span class="badge" data-state="PENDING">제출 전</span></div>
      <dl class="term-list">
        <div><dt>제출 버전</dt><dd>{{ displayText(draft.releaseRef) }}</dd></div>
        <div><dt>납품 내용</dt><dd>{{ displayText(draft.notes) }}</dd></div>
      </dl>
      <div class="actions">
        <template v-for="artifact in draft.artifacts" :key="artifact.artifactId">
          <a v-if="/^https?:\/\//i.test(artifact.url)" class="button-link" :href="artifact.url" target="_blank" rel="noopener noreferrer">{{ displayText(artifact.label) }} <ExternalLink :size="15" /></a>
          <span v-else>{{ displayText(artifact.label) }}</span>
        </template>
      </div>
      <section class="delivery-checklist">
        <h4>개발자 확인 결과</h4>
        <ul><li v-for="check in draft.checks" :key="check.criterionId">
          <div class="workflow-bar"><strong>{{ criterionName(check.criterionId) }}</strong>
          <span class="badge" :data-state="check.result === 'PASS' ? 'COMPLETE' : check.result === 'FAIL' ? 'CANCELED' : 'PENDING'">{{ checkLabels[check.result] }}</span></div>
          <p v-if="check.evidence">{{ displayText(check.evidence) }}</p>
          <DeliveryCheckDetails v-if="check.verification" :verification="check.verification" :artifacts="draft.artifacts" />
        </li></ul>
        <ul v-if="draft.corrections.length"><li v-for="fix in draft.corrections" :key="fix.workRequestId">
          {{ criterionName(fix.criterionId) }} — {{ displayText(fix.correctionText) }} / {{ displayText(fix.verificationText) }}
        </li></ul>
      </section>
      <template v-if="canCreate">
        <label class="inline"><input v-model="confirmed" type="checkbox" :disabled="busy"> 초안에 적은 내용과 증빙 링크를 의뢰인에게 보내요.</label>
        <div class="actions draft-actions">
          <button type="button" :disabled="busy" @click="editDraft">초안 수정</button>
          <button class="primary" type="button" :disabled="busy || !confirmed" @click="deliver('submit', draft)">납품본 제출</button>
        </div>
      </template>
    </section>

    <button v-if="canCreate && !form && !draft" :class="{ primary: !canRequest }" type="button" :disabled="busy" @click="startForm">
      {{ active ? (inspection ? '재납품 작성' : '교체 납품 작성') : '첫 납품 작성' }}
    </button>

    <form v-if="form" class="fields delivery-editor" @submit.prevent="create">
      <div class="workflow-bar"><h3>{{ draft ? '납품 초안 수정' : '제출할 작업물' }}</h3><button type="button" class="text-link" :disabled="busy" @click="form = null">작성 취소</button></div>
      <p v-if="draft" class="muted">저장하면 이전 초안은 기록에 남고 최신 초안만 제출할 수 있어요.</p>
      <p v-if="form.previousDeliveryId && active" class="source-delivery">이전 납품본 #{{ active.deliveryNo }} · <strong>{{ displayText(active.releaseRef) }}</strong></p>
      <fieldset :disabled="busy || !canCreate || state?.stateEpoch !== form.expectedEpoch" class="fields">
        <section class="delivery-basics">
        <label>납품 버전<input placeholder="예) 예약 페이지 1.1" v-model="form.releaseRef" required maxlength="120"></label>
        <label>제출 안내<textarea placeholder="작업물을 여는 방법과 주요 변경 사항을 적어 주세요." v-model="form.notes" required maxlength="2000" rows="3"></textarea></label>
        </section>
        <section class="artifact-section">
        <h4><ExternalLink :size="18" aria-hidden="true" /> 작업물 링크</h4><small class="muted">비밀번호나 접근 토큰이 포함된 링크는 제외해 주세요.</small>
        <fieldset v-for="(artifact, index) in form.artifacts" :key="index" class="fields artifact-row" :aria-label="'작업물 ' + (index + 1)">
          <label>작업물 이름<input placeholder="예) 예약 페이지" v-model="artifact.label" required maxlength="160"></label>
          <label>주소<input placeholder="https://" v-model="artifact.url" type="url" required maxlength="1000"></label>
          <button v-if="form.artifacts.length > 1" type="button" @click="dropArtifact(index)">링크 삭제</button>
        </fieldset>
        <button class="more-artifact" type="button" :disabled="form.artifacts.length === 20" @click="form.artifacts.push({ label: '', url: '' })">+ 링크 추가</button>
        </section>
        <h4 v-if="form.corrections.length">수정 요청과 조치 결과</h4>
        <fieldset v-for="fix in form.corrections" :key="fix.workRequestId" class="fields fixes">
          <legend>{{ criterionName(fix.criterionId) }}</legend>
          <div class="reported-issue" v-if="inspection?.criteria.find(item => item.criterionId === fix.criterionId)?.actualResult">
            <strong>의뢰인이 발견한 문제</strong>
            <p>{{ displayText(inspection.criteria.find(item => item.criterionId === fix.criterionId)?.actualResult) }}</p>
          </div>
          <label>수정한 내용<textarea v-model="fix.correctionText" required maxlength="2000" rows="2"></textarea></label>
          <label>수정 후 확인 결과<textarea v-model="fix.verificationText" required maxlength="2000" rows="2"></textarea></label>
          <label>연결 증빙<select v-model="fix.evidenceArtifactIndex">
            <option :value="null">선택 안 함</option>
            <option v-for="(artifact, index) in form.artifacts" :key="index" :value="index">{{ displayText(artifact.label || '증빙 ' + (index + 1)) }}</option>
          </select></label>
        </fieldset>
        <h4><PackageCheck :size="19" aria-hidden="true" /> 제출 전 확인</h4>
        <fieldset v-for="(check, index) in form.checks" :key="check.criterionId" class="fields self-check">
          <legend>{{ criterionName(check.criterionId) }}</legend>
          <p class="expected"><strong>예상 결과</strong>{{ displayText(agreement.contract.criteria[index]?.expectedResult) }}</p>
          <label>자체 확인 결과<select v-model="check.result"><option v-for="(label, key) in checkLabels" :key="key" :value="key">{{ label }}</option></select></label>
          <template v-if="check.result !== 'NOT_RUN'">
            <label>확인 환경<textarea v-model="check.verification.testEnvironment" required maxlength="1000" rows="2"></textarea></label>
            <label>입력한 값<textarea v-model="check.verification.testInput" required maxlength="2000" rows="2"></textarea></label>
          </template>
          <label>{{ check.result === 'NOT_RUN' ? '미실행 사유' : '관찰 결과' }}
            <textarea v-model="check.evidence" required maxlength="2000" rows="2"></textarea>
          </label>
          <fieldset v-if="check.result !== 'NOT_RUN'" class="fields">
            <legend>항목에 연결할 증빙 (선택)</legend>
            <label v-for="(artifact, evidenceIndex) in form.artifacts" :key="evidenceIndex" class="inline">
              <input v-model="check.verification.evidenceArtifactIndices" type="checkbox" :value="evidenceIndex">
              {{ displayText(artifact.label || '증빙 ' + (evidenceIndex + 1)) }}
            </label>
          </fieldset>
        </fieldset>
        <button type="submit" class="primary">{{ draft ? '수정 내용 저장' : '납품 초안 저장' }}</button>
      </fieldset>
      <p v-if="ready && state?.stateEpoch !== form.expectedEpoch">납품 기준이 바뀌었어요. 새 초안을 작성하세요.</p>

    </form>

    <section v-if="priorDeliveries.length || cursor" class="fields">
      <h3>이전 버전</h3>
      <article v-for="row in priorDeliveries" :key="row.deliveryId" class="fields">
        <strong>{{ row.status === 'DRAFT' ? '미제출 초안' : '납품본' }} #{{ row.deliveryNo }} · {{ displayText(row.releaseRef) }}</strong>
        <p class="delivery-notes">{{ displayText(row.notes) }}</p>
        <ul v-if="row.artifacts.length"><li v-for="artifact in row.artifacts" :key="artifact.artifactId">
          <a v-if="/^https?:\/\//i.test(artifact.url)" :href="artifact.url" target="_blank" rel="noopener noreferrer">{{ displayText(artifact.label) }}</a>
          <span v-else>{{ displayText(artifact.label) }}</span>
        </li></ul>
        <section class="delivery-checklist" v-if="row.checks.length">
          <h4>개발자 확인 결과</h4>
          <ul><li v-for="check in row.checks" :key="check.criterionId">
            <div class="workflow-bar"><strong>{{ criterionName(check.criterionId) }}</strong>
          <span class="badge" :data-state="check.result === 'PASS' ? 'COMPLETE' : check.result === 'FAIL' ? 'CANCELED' : 'PENDING'">{{ checkLabels[check.result] }}</span></div>
          <p v-if="check.evidence">{{ displayText(check.evidence) }}</p>
            <DeliveryCheckDetails v-if="check.verification" :verification="check.verification" :artifacts="row.artifacts" />
          </li></ul>
        </section>
        <p v-if="row.submittedAt">제출 {{ displayDate(row.submittedAt) }}</p>
      </article>
      <button v-if="cursor" type="button" :disabled="busy" @click="run(async () => {
        const page = await listDeliveries(workspaceId, cursor ?? undefined)
        rows.push(...page.items)
        cursor = page.nextCursor
      })">납품 이력 더 보기</button>
    </section>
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
.delivery-checklist > ul { list-style:none; display:grid; gap:10px; padding:0; }
.delivery-checklist > ul > li { border:1px solid var(--border); padding:16px; border-radius:10px; }
.delivery .delivery-current { border:1px solid var(--border); padding:18px; border-radius:14px; }
.delivery :is(h3,h4,p) { margin:0; }
.delivery .delivery-checklist h4 { margin-bottom:10px; }
.reported-issue { display:grid; gap:6px; padding:14px; background:#fff6ec; border-radius:10px; overflow-wrap:anywhere; }
.reported-issue strong { color:#92400e; font-size:14px; }
.team-app .delivery .delivery-current,.team-app .delivery .delivery-checklist > ul > li { border:0; border-radius:0; padding:0; }
.team-app .delivery .delivery-current { gap:20px; }
.team-app .delivery .delivery-current .info-block { background:transparent; padding:0; line-height:1.75; }
.team-app .delivery .delivery-checklist ul { gap:0; margin:12px 0 0; }
.team-app .delivery .delivery-checklist > ul > li { border-top:1px solid var(--border); padding-block:16px; }
.team-app .delivery .delivery-checklist li p { margin-top:8px; color:var(--muted); }
.team-app .delivery .delivery-current > button { justify-self:end; }
.team-app .delivery .delivery-editor > fieldset.fields > fieldset.fields { background:transparent; padding:0; border:0; border-radius:0; margin:0; gap:16px; }
.team-app .delivery .delivery-editor h4 { display:flex; gap:10px; align-items:center; padding-top:24px; margin:10px 0 0; font-size:19px; }
.team-app .delivery .delivery-editor label { gap:9px; font-size:14px; font-weight:600; color:#4d5968; }
.team-app .delivery .delivery-editor :is(textarea,select,input:not([type=checkbox])) { font-size:16px; font-weight:400; color:var(--ink); }
.team-app .delivery .delivery-editor > fieldset > .more-artifact { justify-self:start; background:none; border:0; padding:0; color:#1d5286; }
.team-app .delivery .delivery-editor .expected { display:flex; gap:14px; flex-wrap:wrap; line-height:1.65; }
.expected strong { color:var(--muted); font-size:14px; }
.team-app .delivery .delivery-editor .fixes,.team-app .delivery .delivery-editor .self-check { grid-template-columns:repeat(auto-fit,minmax(min(250px,100%),1fr)); }
.team-app .delivery .delivery-editor :is(.fixes,.self-check) > :is(legend,div,p,fieldset,label:has(select)) { grid-column:1/-1; }
.team-app .delivery .delivery-editor .self-check + .self-check { margin-top:8px; padding-top:18px; border-top:1px solid var(--border); }
.team-app .delivery .delivery-editor .self-check > fieldset { padding:10px 0; border:0; }
.team-app .delivery .delivery-editor .reported-issue { background:#fff6eb; padding:16px; border:0; border-radius:10px; line-height:1.7; }
.team-app .delivery .delivery-editor > fieldset { display:grid; gap:24px; padding:0; border:0; min-width:0; }
.delivery-editor .delivery-basics,.delivery-editor .artifact-section { display:grid; gap:16px; min-width:0; }
.team-app .delivery-editor .artifact-section { background:var(--soft); padding:20px; border-radius:14px; gap:12px; }
.team-app .delivery-editor .artifact-section h4 { display:flex; align-items:center; gap:8px; margin:0; font-size:18px; }
.team-app .delivery-editor .artifact-section .artifact-row { display:grid; grid-template-columns:minmax(0,1fr) minmax(0,1.8fr) auto; padding:8px 0; margin:0; gap:14px; align-items:end; background:transparent; border:0; }
.team-app .delivery-editor .artifact-section .more-artifact { justify-self:start; margin:0; }
.team-app .delivery-editor label:not(.inline) { display:grid; gap:8px; min-width:0; font-size:14px; font-weight:600; }
.team-app .delivery-editor :is(input:not([type=checkbox]),textarea) { background:white; color:var(--ink); border:1px solid #ccd3dc; border-radius:10px; padding:12px 14px; font-size:16px; line-height:1.6; font-weight:400; width:100%; min-width:0; }
.team-app .delivery-editor textarea { min-height:108px; resize:vertical; }
.team-app .delivery-editor :is(input,textarea):focus-visible { outline:3px solid #dce8ff; border-color:#456db9; }
.team-app .delivery .delivery-current { gap:18px; line-height:1.7; }
.delivery-current .section-heading h3 { font-size:22px; margin:0; }
.delivery-current :is(.info-block strong,h4), .delivery .delivery-checklist h4 { font-size:18px; display:block; margin:12px 0 4px; }
.team-app .delivery .delivery-links { margin:0; padding:0; }
.delivery .delivery-current .facts { background:var(--soft); padding:18px; border-radius:12px; }
@media(max-width:720px){.team-app .delivery-editor .artifact-section .artifact-row { grid-template-columns:minmax(0,1fr); }}
.team-app .delivery .draft-actions { justify-content:flex-end; gap:12px; padding-top:8px; }
.team-app .delivery-current .access-note { margin:0; padding:14px 16px; background:#eef5fc; border-radius:10px; line-height:1.7; word-break:keep-all; overflow-wrap:anywhere; }
.team-app .delivery .delivery-editor .delivery-basics,.team-app .delivery .delivery-editor .artifact-section,
.team-app .delivery .delivery-editor > fieldset.fields > fieldset:is(.fixes,.self-check) { padding:clamp(14px,2vw,22px); border:1px solid var(--border); border-radius:14px; gap:18px; min-width:0; }
.team-app .delivery .delivery-editor .artifact-section h4 { padding:0; }
.team-app .delivery .delivery-editor :is(.fixes,.self-check) legend { float:left; width:100%; padding:0; margin:0; }
.team-app .delivery .delivery-editor .fixes { grid-template-columns:repeat(2,minmax(0,1fr)); align-items:start; }
.team-app .delivery .fixes label { min-width:0; }
.team-app .delivery .fixes textarea { min-height:126px; }
@media(max-width:680px) { .team-app .delivery .delivery-editor .fixes { grid-template-columns:minmax(0,1fr); } }
</style>

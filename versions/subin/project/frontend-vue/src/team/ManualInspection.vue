<script setup lang="ts">
import { computed, ref } from 'vue'
import InspectionHelpPanel from './InspectionHelpPanel.vue'
import DeliveryCheckDetails from './DeliveryCheckDetails.vue'
import { ApiError, submitInspection } from './change-api'
import type { Inspection, InspectionObservation, InspectionResult } from './change-api'
import { developerCheckLabels, inspectionStatusLabels } from './contract-format'

const props = defineProps<{ row: Inspection; client: boolean; archived: boolean; initialHelp?: string }>()
const emit = defineEmits<{ updated: [row: Inspection]; refresh: []; busy: [value: boolean] }>()
const results: Record<InspectionResult, string> = {
  UNCHECKED: '미확인', PASS: '정상', FAIL: '문제 발견', BLOCKED: '확인 어려움',
  EVIDENCE_PENDING: '증빙 대기', RECHECK: '재확인 필요',
}
const editor = ref<InspectionObservation | null>(null)
const correction = ref('')
const confirmAcceptance = ref(false)
const stale = ref(false)
const busy = ref(false)
const error = ref('')
const notice = ref('')
const selectedHelp = ref(props.initialHelp)
let attempt: { signature: string; key: string } | undefined

const writable = computed(() => props.client && !props.archived && props.row.basisCurrent && props.row.status === 'OPEN')
const criteria = computed(() => {
  const corrections = new Map(props.row.delivery.corrections.map(item => [item.criterionId, item]))
  return props.row.criteria.map(item => {
    const correction = corrections.get(item.criterionId)
    const correctionArtifact = props.row.delivery.artifacts.find(artifact => artifact.artifactId === correction?.artifactId)
    const verification = props.row.delivery.checks.find(check => check.criterionId === item.criterionId)?.verification
    return { ...item, correction, correctionArtifact, verification }
  })
})
const deliveryArtifacts = computed(() => {
  const correctionIds = new Set(criteria.value.map(item => item.correctionArtifact?.artifactId))
  return props.row.delivery.artifacts.filter(artifact => !correctionIds.has(artifact.artifactId))
})
const failed = computed(() => props.row.criteria.filter(item => ['FAIL', 'RECHECK'].includes(item.result)))
const acceptanceBlock = computed(() => props.row.acceptanceBlockReason
  || (!props.row.criteria.some(item => item.required) ? '필수 검수 기준이 없어요. 최신 계약과 검수 항목을 다시 확인해 주세요.' : '')
  || (!props.row.delivery.accessConfirmedAt ? '‘납품’에서 링크를 열어 보고 ‘납품본 접근 확인 기록’을 눌러 주세요.' : ''))
const canAccept = computed(() => !acceptanceBlock.value && !failed.value.length
  && props.row.criteria.every(item => !item.required || item.result === 'PASS'))

function edit(item: InspectionObservation) {
  const { criterionId, result, actualResult, evidenceArtifactIds } = item
  editor.value = { criterionId, result, actualResult, evidenceArtifactIds: [...evidenceArtifactIds] }
  error.value = ''
}

async function save(action: Parameters<typeof submitInspection>[1], details: Parameters<typeof submitInspection>[2],
  success: string) {
  if (!writable.value || busy.value || stale.value || (action === 'accept' && !canAccept.value)) return
  const row = props.row
  const signature = JSON.stringify([row.inspectionId, row.rowVersion, row.stateEpoch, action, details])
  if (attempt?.signature !== signature) attempt = { signature, key: crypto.randomUUID() }
  busy.value = true
  emit('busy', true)
  error.value = notice.value = ''
  try {
    const updated = await submitInspection(row, action, details, attempt.key)
    editor.value = null
    confirmAcceptance.value = false
    if (action === 'changes-request') correction.value = ''
    notice.value = success
    attempt = undefined
    emit('updated', updated)
  } catch (cause) {
    const code = cause instanceof ApiError ? cause.code : ''
    stale.value = ['STALE_REVISION', 'IDEMPOTENCY_EXPIRED'].includes(code)
    error.value = ({
      STALE_REVISION: '다른 작업으로 검수 기준이 바뀌었어요. 최신 검수 내용을 불러와 주세요.',
      IDEMPOTENCY_EXPIRED: '이전 요청 결과를 확인하려면 최신 검수 내용을 불러와 주세요.',
      INSPECTION_NOT_READY: cause instanceof ApiError ? cause.message : '현재 납품본의 확인 조건을 확인해 주세요.',
      STATE_CONFLICT: '현재 검수 상태에서는 이 작업을 할 수 없어요.',
      VALIDATION_FAILED: '확인 내용과 선택한 항목을 다시 확인해 주세요.',
    } as Record<string, string>)[code] ?? '검수 내용을 저장하지 못했어요. 다시 시도해 주세요.'
  } finally {
    busy.value = false
    emit('busy', false)
  }
}

function helpUpdated(updated: Inspection, message: string, helpId: string) {
  selectedHelp.value = helpId
  confirmAcceptance.value = false
  error.value = ''
  notice.value = message
  emit('updated', updated)
}

function record() {
  const observation = editor.value
  if (!observation) return
  return save('observations', { observations: [{ ...observation, actualResult: observation.actualResult.trim() }] },
    '직접 확인한 결과를 저장했어요.')
}
</script>

<template>
  <div class="manual fields">
    <h3>직접 검수 <span class="badge" :data-state="row.status === 'OPEN' ? 'REVIEWING' : row.status">{{ inspectionStatusLabels[row.status] ?? '상태 확인 필요' }}</span></h3>
    <p v-if="notice" role="status">{{ notice }}</p>
    <p v-if="error" role="alert">{{ error }}</p>
    <button v-if="stale" type="button" @click="emit('refresh')">최신 검수 불러오기</button>
    <p v-if="writable && !editor" class="muted">아래 항목마다 예상 결과와 실제 동작을 비교하고 ‘결과 기록’을 눌러 주세요.</p>
    <ul v-if="deliveryArtifacts.length" aria-label="납품 증빙">
      <li v-for="artifact in deliveryArtifacts" :key="artifact.artifactId">
        <a v-if="/^https?:\/\//i.test(artifact.url)" :href="artifact.url" target="_blank" rel="noopener noreferrer">{{ artifact.label }}</a>
        <span v-else>{{ artifact.label }}</span>
      </li>
    </ul>
    <article v-for="item in criteria" :key="item.criterionId" class="fields">
      <h4>{{ item.title }} <small v-if="item.required">필수</small></h4>
      <dl>
        <dt>확인 방법</dt><dd>{{ item.method }}</dd>
        <dt>예상 결과</dt><dd>{{ item.expectedResult }}</dd>
        <template v-if="item.environmentNote"><dt>확인 환경</dt><dd>{{ item.environmentNote }}</dd></template>
        <template v-if="item.correction">
          <dt>이전 검수에서 발견한 문제</dt><dd>{{ item.correction.observedProblem }}</dd>
          <dt>개발자가 수정한 내용</dt><dd>{{ item.correction.correctionText }}</dd>
          <dt>수정 후 개발자 확인</dt><dd>{{ item.correction.verificationText }}</dd>
          <template v-if="item.correctionArtifact">
            <dt>수정 증빙</dt>
            <dd>
              <a v-if="/^https?:\/\//i.test(item.correctionArtifact.url)" :href="item.correctionArtifact.url" target="_blank" rel="noopener noreferrer">{{ item.correctionArtifact.label }}</a>
              <span v-else>{{ item.correctionArtifact.label }}</span>
            </dd>
          </template>
        </template>
        <template v-if="item.developerResult">
          <dt>개발자 자체 확인</dt>
          <dd>{{ developerCheckLabels[item.developerResult] }}<template v-if="item.developerEvidence"> · {{ item.developerEvidence }}</template>
            <DeliveryCheckDetails v-if="item.verification" :verification="item.verification" :artifacts="row.delivery.artifacts" />
          </dd>
        </template>
        <dt>검수 결과</dt><dd><span class="badge" :data-state="item.result">{{ results[item.result] }}</span></dd>
        <template v-if="item.actualResult"><dt>직접 확인한 내용</dt><dd>{{ item.actualResult }}</dd></template>
        <template v-if="item.evidenceArtifactIds.length">
          <dt>연결한 증빙</dt>
          <dd>{{ row.delivery.artifacts.filter(artifact => item.evidenceArtifactIds.includes(artifact.artifactId)).map(artifact => artifact.label).join(', ') }}</dd>
        </template>
      </dl>
      <form v-if="writable && editor?.criterionId === item.criterionId" class="fields" @submit.prevent="record">
        <fieldset :disabled="busy || stale" class="fields">
          <label>검수 결과
            <select v-model="editor.result"><option v-for="(label, code) in results" :key="code" :value="code">{{ label }}</option></select>
          </label>
          <p v-if="['BLOCKED', 'EVIDENCE_PENDING'].includes(editor.result)" class="muted">확인하기 어려운 이유를 적고 저장하면 아래 ‘검수 도움’에서 개발자에게 방법이나 증빙을 요청할 수 있어요.</p>
          <p v-else-if="['FAIL', 'RECHECK'].includes(editor.result)" class="muted">예상과 다른 점을 적고 저장하세요. 아래에서 수정할 항목을 모아 개발자에게 보낼 수 있어요.</p>
          <label>직접 확인한 내용
            <textarea v-model="editor.actualResult" rows="3" maxlength="2000" :required="editor.result !== 'UNCHECKED'"></textarea>
          </label>
          <fieldset v-if="row.delivery.artifacts.length" class="fields">
            <legend>확인한 증빙</legend>
            <label v-for="artifact in row.delivery.artifacts" :key="artifact.artifactId" class="inline">
              <input v-model="editor.evidenceArtifactIds" type="checkbox" :value="artifact.artifactId"> {{ artifact.label }}
            </label>
          </fieldset>
          <div class="review-actions">
            <button type="submit" :disabled="editor.result !== 'UNCHECKED' && !editor.actualResult.trim()">검수 결과 저장</button>
            <button type="button" @click="editor = null">취소</button>
          </div>
        </fieldset>
      </form>
      <button v-else-if="writable" type="button" :disabled="busy || stale || !!editor" @click="edit(item)">결과 기록</button>
    </article>
    <InspectionHelpPanel :key="row.inspectionId + ':' + row.rowVersion" :row="row" :client="client"
      :archived="archived" :disabled="busy || stale || !!editor" :initial-help="selectedHelp" @updated="helpUpdated"
      @busy="busy = $event; emit('busy', $event)" @refresh="emit('refresh')" />
    <template v-if="writable">
      <form v-if="failed.length" class="fields" @submit.prevent="save('changes-request',
        { criterionIds: failed.map(item => item.criterionId), message: correction.trim() }, '수정 요청을 보냈어요.')">
        <p>‘문제 발견’ 또는 ‘재확인 필요’로 저장한 {{ failed.length }}개 항목을 함께 보냅니다.</p>
        <ul><li v-for="item in failed" :key="item.criterionId">{{ item.title }}</li></ul>
        <label>수정 요청 내용<textarea v-model="correction" required maxlength="2000" rows="3" :disabled="busy || stale || !!editor"></textarea></label>
        <button type="submit" :disabled="busy || stale || !!editor || !correction.trim()">수정 요청 보내기</button>
      </form>
      <form v-else-if="canAccept" class="fields"
        @submit.prevent="confirmAcceptance && save('accept', { confirmAcceptance: true }, '검수를 합격 처리했어요.')">
        <p class="muted">합격 처리하면 검수가 끝나고 의뢰인이 정산을 시작할 수 있어요.</p>
        <label class="inline"><input v-model="confirmAcceptance" type="checkbox" :disabled="busy || stale || !!editor"> 계약의 필수 항목을 직접 확인했어요.</label>
        <button type="submit" :disabled="busy || stale || !!editor || !confirmAcceptance">검수 합격 처리</button>
      </form>
      <p v-else>{{ acceptanceBlock || '필수 항목을 모두 정상으로 저장하면 검수를 합격 처리할 수 있어요.' }}</p>
    </template>
  </div>
</template>

<style scoped>
.manual { border-top: 1px solid var(--border); padding-top: 1rem; }
h3, h4, p { margin: 0; }
.manual article { border-top: 1px solid var(--border); padding-top: .75rem; }
small { color: var(--muted); font-size: .875rem; font-weight: 500; }
.review-actions, .inline { display: flex; gap: .5rem; align-items: center; flex-wrap: wrap; }
article > dl { display: grid; grid-template-columns: minmax(6.25rem, max-content) 1fr; gap: .3rem .6rem; margin: 0; }
dt { font-weight: 650; }
dd { margin: 0; white-space: pre-wrap; }
fieldset { min-width: 0; padding: .5rem; border: 1px solid var(--border); border-radius: .5rem; }
label { display: grid; gap: .4rem; }
textarea, select { width: 100%; font: inherit; padding: .55rem; border: 1px solid var(--border); border-radius: .4rem; }
button { justify-self: start; border: 0; border-radius: .45rem; background: var(--blue); color: white; padding: .6rem .85rem; font: inherit; }
button:disabled { opacity: .55; }
.manual > article > button { color:var(--blue-dark); border:1px solid #7995d7; background:white; font-weight:650; }
.manual > form > button { min-width:144px; font-weight:650; }
@media(min-width:761px) {
  .manual > article > button, .manual > form > button { width:fit-content; align-self:flex-start; justify-self:start; }
}
@media(max-width:760px) {
  .manual > article > button, .manual > form > button { width:100%; }
}
</style>

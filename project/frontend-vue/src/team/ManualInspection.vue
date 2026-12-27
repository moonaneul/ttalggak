<script setup lang="ts">
import { displayText } from "./display-label"
import { CircleAlert, Wrench, ListChecks } from "lucide-vue-next"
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
  || (!props.row.delivery.accessConfirmedAt ? '‘납품’ 탭에서 자료를 열어 보고 ‘납품 자료가 열려요’를 눌러 주세요.' : ''))
const canAccept = computed(() => !acceptanceBlock.value && !failed.value.length
  && props.row.criteria.every(item => !item.required || item.result === 'PASS'))

function edit(item: InspectionObservation) {
  const { criterionId, result, actualResult, evidenceArtifactIds } = item
  editor.value = { criterionId, result, actualResult, evidenceArtifactIds: [...evidenceArtifactIds] }
  error.value = ''
}

async function save(action: Parameters<typeof submitInspection>[1], details: Parameters<typeof submitInspection>[2],
  success: string) {
  if (!writable.value || busy.value || stale.value) return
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
      INSPECTION_NOT_READY: cause instanceof ApiError ? cause.message : '이번 납품본의 검수 조건을 살펴봐 주세요.',
      STATE_CONFLICT: '현재 검수 상태에서는 이 작업을 할 수 없어요.',
      VALIDATION_FAILED: '선택한 항목과 입력한 내용을 다시 확인해 주세요.',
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
    <h3>{{ client ? '내 검수 결과' : '의뢰인 검수 결과' }} <span class="badge" :data-state="row.status === 'OPEN' ? 'REVIEWING' : row.status">{{ inspectionStatusLabels[row.status] ?? row.status }}</span></h3>
    <p v-if="notice" role="status">{{ notice }}</p>
    <p v-if="error" role="alert">{{ error }}</p>
    <button v-if="stale" type="button" @click="emit('refresh')">최신 검수 불러오기</button>
    <ul v-if="deliveryArtifacts.length" aria-label="납품 증빙">
      <li v-for="artifact in deliveryArtifacts" :key="artifact.artifactId">
        <a v-if="/^https?:\/\//i.test(artifact.url)" :href="artifact.url" target="_blank" rel="noopener noreferrer">{{ displayText(artifact.label) }}</a>
        <span v-else>{{ displayText(artifact.label) }}</span>
      </li>
    </ul>
    <p v-if="writable && !canAccept" class="acceptance-note">{{ acceptanceBlock || '필수 항목을 모두 ‘정상’으로 저장하면 검수 합격을 확정할 수 있어요.' }}</p>
    <article v-for="item in criteria" :key="item.criterionId" :data-criterion-id="item.criterionId" class="fields" tabindex="-1">
      <div class="workflow-bar"><h4>{{ displayText(item.title) }} <span v-if="item.required" class="badge">필수</span></h4><span class="badge" :data-state="item.result">{{ results[item.result] }}</span></div>
      <div class="fix-summary" v-if="item.correction">
        <div><strong><CircleAlert :size="17" aria-hidden="true" /> 이전 문제</strong><p>{{ displayText(item.correction.observedProblem) }}</p></div>
        <div><strong><Wrench :size="17" aria-hidden="true" /> 개발자 수정</strong><p>{{ displayText(item.correction.correctionText) }}</p></div>
        <div><strong><ListChecks :size="17" aria-hidden="true" /> 수정 후 확인</strong><p>{{ displayText(item.correction.verificationText) }}</p></div>
      </div>
      <dl>
        <dt>확인 방법</dt><dd>{{ displayText(item.method) }}</dd>
        <dt>예상 결과</dt><dd>{{ displayText(item.expectedResult) }}</dd>
        <template v-if="item.environmentNote"><dt>확인 환경</dt><dd>{{ displayText(item.environmentNote) }}</dd></template>
        <template v-if="item.correction">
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
          <dd>{{ developerCheckLabels[item.developerResult] }}<template v-if="item.developerEvidence"> · {{ displayText(item.developerEvidence) }}</template>
            <DeliveryCheckDetails v-if="item.verification" :verification="item.verification" :artifacts="row.delivery.artifacts" />
          </dd>
        </template>

        <template v-if="item.actualResult"><dt>직접 확인한 내용</dt><dd>{{ displayText(item.actualResult) }}</dd></template>
        <template v-if="item.evidenceArtifactIds.length">
          <dt>연결한 증빙</dt>
          <dd>{{ displayText(row.delivery.artifacts.filter(artifact => item.evidenceArtifactIds.includes(artifact.artifactId)).map(artifact => artifact.label).join(', ')) }}</dd>
        </template>
      </dl>
      <form v-if="writable && editor?.criterionId === item.criterionId" class="fields result-form" @submit.prevent="record">
        <fieldset :disabled="busy || stale" class="fields">
          <label>검수 결과
            <select v-model="editor.result"><option v-for="(label, code) in results" :key="code" :value="code">{{ label }}</option></select>
          </label>
          <label>직접 확인한 내용
            <textarea v-model="editor.actualResult" rows="3" maxlength="2000" :required="editor.result !== 'UNCHECKED'"></textarea>
          </label>
          <fieldset v-if="row.delivery.artifacts.length" class="fields">
            <legend>확인한 증빙</legend>
            <label v-for="artifact in row.delivery.artifacts" :key="artifact.artifactId" class="inline">
              <input v-model="editor.evidenceArtifactIds" type="checkbox" :value="artifact.artifactId"> {{ displayText(artifact.label) }}
            </label>
          </fieldset>
          <div class="review-actions">
            <button class="primary" type="submit" :disabled="editor.result !== 'UNCHECKED' && !editor.actualResult.trim()">검수 결과 저장</button>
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
        <h4>개발자에게 수정 요청 <span class="badge">{{ failed.length }}개 항목</span></h4>
        <label>수정 요청 내용<textarea v-model="correction" required maxlength="2000" rows="3" :disabled="busy || stale || !!editor"></textarea></label>
        <button type="submit" :disabled="busy || stale || !!editor || !correction.trim()">수정 요청 보내기</button>
      </form>
      <form v-else-if="canAccept" class="fields"
        @submit.prevent="confirmAcceptance && save('accept', { confirmAcceptance: true }, '납품본이 검수를 통과했어요.')">
        <label class="inline"><input v-model="confirmAcceptance" type="checkbox" :disabled="busy || stale || !!editor"> 계약의 필수 항목을 직접 확인했어요.</label>
        <button type="submit" :disabled="busy || stale || !!editor || !confirmAcceptance">검수 합격 처리</button>
      </form>

    </template>
  </div>
</template>

<style scoped>
.manual { border-top: 1px solid var(--border); padding-top: 1rem; }
h3, h4, p { margin: 0; }
.manual article { border-top: 1px solid var(--border); padding-top: .75rem; }
small { color: var(--muted); font-size: .875rem; font-weight: 500; }
.review-actions, .inline { display: flex; gap: .5rem; align-items: center; flex-wrap: wrap; }
dl { display: grid; grid-template-columns: minmax(6.25rem, max-content) 1fr; gap: .3rem .6rem; margin: 0; }
dt { font-weight: 650; }
dd { margin: 0; white-space: pre-wrap; }
fieldset { min-width: 0; padding: .5rem; border: 1px solid var(--border); border-radius: .5rem; }
label { display: grid; gap: .4rem; }
textarea, select { width: 100%; font: inherit; padding: .55rem; border: 1px solid var(--border); border-radius: .4rem; }
button { justify-self: start; border: 0; border-radius: .45rem; background: var(--blue); color: white; padding: .6rem .85rem; font: inherit; }
button:disabled { opacity: .55; }
.team-app .review .manual { border-top:0; padding-top:0; }
.team-app .review .manual > article { padding:22px 0 4px; border:0; border-radius:0; border-top:1px solid var(--border); gap:18px; }
.team-app .review .manual > article dl { padding:0; background:none; line-height:1.65; }
.fix-summary { display:grid; gap:12px; }
.fix-summary > div { display:grid; grid-template-columns:110px 1fr; gap:10px; border-left:3px solid #68a89c; padding:4px 14px; line-height:1.65; }
.fix-summary > div:first-child { border-color:#dd9a63; }
.fix-summary strong { color:#146048; font-size:14px; }
.fix-summary div:first-child strong { color:#914619; }
.fix-summary p { white-space:pre-wrap; }
.manual > ul { display:flex; flex-wrap:wrap; list-style:none; margin:0; padding:0; gap:10px; }
.manual > ul a { text-underline-offset:4px; }
@media(max-width:600px){ .fix-summary > div { grid-template-columns:1fr; gap:4px; } }
.team-app .manual .fix-summary { display:grid; grid-template-columns:repeat(auto-fit,minmax(min(100%,200px),1fr)); gap:14px; }
.team-app .manual .fix-summary > div { display:grid; grid-template-columns:1fr; align-content:start; gap:10px; padding:16px; border:0; border-radius:12px; background:#f0f7f5; }
.team-app .manual .fix-summary > div:first-child { background:#fff5eb; }
.team-app .manual .fix-summary strong { display:flex; align-items:center; gap:8px; font-size:15px; }
.team-app .manual .fix-summary p { margin:0; line-height:1.7; font-size:16px; overflow-wrap:anywhere; }
.manual > h3 { display:flex; align-items:center; gap:12px; flex-wrap:wrap; }
.manual .acceptance-note { background:#eef5fc; margin:0; padding:14px 18px; border-radius:10px; line-height:1.65; }
.team-app .manual .result-form > fieldset { display:grid; grid-template-columns:minmax(0,1fr); background:var(--soft); padding:18px; gap:18px; border:0; border-radius:12px; min-width:0; }
.team-app .manual .result-form label:not(.inline) { display:grid; gap:10px; align-content:start; min-width:0; }
.result-form :is(select,textarea) { width:100%; min-width:0; background:white; }
.team-app .manual .result-form fieldset fieldset { display:flex; flex-wrap:wrap; gap:10px; margin:0; padding:0; border:0; }
.result-form legend { margin-bottom:8px; }
.result-form .review-actions { display:flex; gap:12px; justify-content:flex-end; flex-wrap:wrap; }
@media(min-width:820px) { .team-app .manual .result-form > fieldset { grid-template-columns:minmax(0,1fr) minmax(0,2fr); }
.result-form fieldset fieldset,.result-form .review-actions { grid-column:1/-1; } }
</style>

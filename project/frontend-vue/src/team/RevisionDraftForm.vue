<script setup lang="ts">
import DateInput from './DateInput.vue'
import { displayText } from "./display-label"
import { Trash2 } from "lucide-vue-next"
import WonInput from './WonInput.vue'
import HelpTip from "./HelpTip.vue"
import { computed, reactive, ref } from 'vue'
import type { Agreement, ChangeConditionsInput, ChangeCriterionInput, ChangeDraftInput, ChangeScopeInput, Job } from './change-api'
import { environmentNote } from './contract-format'
import ContractImpact from './ContractImpact.vue'
import type { Proposal } from './intake-api'
import type { ContractSnapshot } from './contract-types'

const props = defineProps<{ agreement: Agreement; counterSeed?: Proposal; counterProposalId?: string; aiReview?: Job }>()
const emit = defineEmits<{ save: [draft: ChangeDraftInput]; cancel: [] }>()
const maxScopes = 50
const maxCriteria = 10
const kinds = { FUNCTION: '기능', QUALITY: '품질', DELIVERABLE: '납품물' } as const
type CriterionForm = ChangeCriterionInput & { key: string }
type ScopeForm = Omit<ChangeScopeInput, 'criteria'> & { key: string; criteria: CriterionForm[] }

function newCriterion(): CriterionForm {
  return { key: crypto.randomUUID(), inspectorType: 'CLIENT', method: '', expectedResult: '', environmentNote: '' }
}

function newScope(): ScopeForm {
  return { key: crypto.randomUUID(), requirementId: null, title: '', text: '',
    kind: 'FUNCTION', scopeType: 'INCLUDED', criteria: [newCriterion()] }
}

function scopeFrom(contract: ContractSnapshot, item: ContractSnapshot['items'][number]): Omit<ScopeForm, 'key' | 'requirementId' | 'criteria'> & { criteria: ChangeCriterionInput[] } {
  return {
    title: item.name ?? item.title ?? '', text: item.description,
    kind: item.kind === 'QUALITY' || item.kind === 'DELIVERABLE' ? item.kind : 'FUNCTION',
    scopeType: item.scopeType === 'EXCLUDED' ? 'EXCLUDED' : 'INCLUDED',
    criteria: contract.criteria.filter(criterion => String(criterion.requirementId) === String(item.requirementId)).map(criterion => ({
      inspectorType: criterion.inspectorType, method: criterion.method, expectedResult: criterion.expectedResult,
      environmentNote: environmentNote(criterion.environmentJson),
    })),
  }
}

function counterScopes(proposal: Proposal): ScopeForm[] {
  const baseline = props.agreement.contract
  return proposal.contract.items.flatMap(item => {
    const original = baseline.items.find(prior => String(prior.requirementId) === String(item.requirementId))
    const proposed = scopeFrom(proposal.contract, item)
    if (original && JSON.stringify(proposed) === JSON.stringify(scopeFrom(baseline, original))) return []
    return [{ ...proposed, key: crypto.randomUUID(), requirementId: original ? String(item.requirementId) : null,
      criteria: proposed.criteria.map(criterion => ({ ...criterion, key: crypto.randomUUID() })) }]
  })
}

function conditionsFrom(contract: ContractSnapshot): ChangeConditionsInput {
  const { scheduleAndReview: schedule, terms, payments } = contract
  return {
    taxType: String(schedule.taxType ?? ''), startMode: String(schedule.startMode ?? ''),
    startDate: schedule.startDate ? String(schedule.startDate) : null,
    reviewDays: Number(schedule.reviewDays), recheckDays: Number(schedule.recheckDays),
    reviewStartRule: String(schedule.reviewStartRule ?? ''),
    explicitReviewDate: schedule.explicitReviewDate ? String(schedule.explicitReviewDate) : null,
    paymentClause: terms.supplement?.paymentClause ?? payments[0]?.conditionText ?? '',
    paymentDueDate: payments[0]?.dueDate ?? null,
    additionalCosts: terms.supplement?.additionalCosts ?? '', sourceCodeClause: terms.supplement?.sourceCodeClause ?? '',
    defectSupportClause: terms.supplement?.defectSupportClause ?? '', cancellationClause: terms.supplement?.cancellationClause ?? '',
  }
}

const reviewedAiRunId = ref<string>()
const seed = props.counterSeed?.contract.terms.change
const form = reactive<Omit<ChangeDraftInput, 'patches' | 'conditions' | 'counterProposalId'> & { scopes: ScopeForm[] }>({
  requestKind: seed?.requestKind === 'CORRECTION' ? 'CORRECTION' : 'CHANGE',
  classificationReason: seed?.classificationReason ?? '',
  amountDeltaWon: seed?.amountDeltaWon ?? 0,
  durationDeltaDays: seed?.durationDeltaDays ?? 0,
  scopes: props.counterSeed ? counterScopes(props.counterSeed) : [newScope()],
})
const previewAmount = computed(() => {
  const delta = form.requestKind === 'CORRECTION' ? 0 : form.amountDeltaWon
  const amount = props.agreement.contract.amountWon + delta
  return Number.isSafeInteger(delta) && Number.isSafeInteger(amount) && amount >= 0 ? amount : null
})
const previewDays = computed(() => {
  const days = props.agreement.contract.durationDays + form.durationDeltaDays
  return Number.isSafeInteger(form.durationDeltaDays) && Number.isSafeInteger(days) && days > 0 ? days : null
})
const previousConditions = conditionsFrom(props.agreement.contract)
const seededConditions = props.counterSeed ? conditionsFrom(props.counterSeed.contract) : previousConditions
const conditions = reactive({ ...seededConditions })
const editConditions = ref(JSON.stringify(seededConditions) !== JSON.stringify(previousConditions))
const showConditions = computed(() => form.requestKind === 'CHANGE' && editConditions.value)
const newConditions = computed(() => {
  if (!showConditions.value) return undefined
  const input = {
    ...conditions,
    explicitReviewDate: conditions.reviewStartRule === 'EXPLICIT_DATE' ? conditions.explicitReviewDate || null : null,
    paymentDueDate: conditions.paymentDueDate || null,
  }
  return JSON.stringify(input) === JSON.stringify(previousConditions) ? undefined : input
})
const usedTargets = computed(() => new Set(form.scopes.map(scope => scope.requirementId)))
const tooManyCriteria = computed(() => form.scopes.some(scope => scope.scopeType === 'INCLUDED' && scope.criteria.length > maxCriteria))
const canSave = computed(() => !tooManyCriteria.value && (form.scopes.length > 0 || !!newConditions.value
  || (form.requestKind === 'CHANGE' && form.amountDeltaWon !== 0) || form.durationDeltaDays !== 0))

function chooseItem(scope: ScopeForm) {
  const { items, criteria } = props.agreement.contract
  const item = items.find(item => String(item.requirementId) === scope.requirementId)
  scope.title = item?.name ?? item?.title ?? ''
  scope.text = item?.description ?? ''
  const kind = item?.kind
  scope.kind = kind === 'QUALITY' || kind === 'DELIVERABLE' ? kind : 'FUNCTION'
  scope.scopeType = item?.scopeType === 'EXCLUDED' ? 'EXCLUDED' : 'INCLUDED'
  const saved = criteria.filter(criterion => String(criterion.requirementId) === scope.requirementId)
  scope.criteria = saved.length ? saved.map(criterion => ({
    key: crypto.randomUUID(), inspectorType: criterion.inspectorType, method: criterion.method,
    expectedResult: criterion.expectedResult, environmentNote: environmentNote(criterion.environmentJson),
  })) : [newCriterion()]
}

function save() {
  if (!canSave.value) return
  const { requestKind, classificationReason, amountDeltaWon, durationDeltaDays } = form
  emit('save', {
    requestKind, classificationReason, amountDeltaWon: requestKind === 'CORRECTION' ? 0 : amountDeltaWon, durationDeltaDays,
    conditions: newConditions.value, counterProposalId: props.counterProposalId,
    aiRunId: reviewedAiRunId.value === props.aiReview?.aiRunId ? reviewedAiRunId.value : undefined,
    patches: form.scopes.map(scope => ({
      requirementId: scope.requirementId, title: scope.title, text: scope.text, kind: scope.kind, scopeType: scope.scopeType,
      criteria: scope.scopeType === 'EXCLUDED' ? [] : scope.criteria.map(({ key, ...criterion }) => criterion),
    })),
  })
}
</script>

<template>
  <form class="fields revision-editor" @submit.prevent="save">
    <h3>변경 사유</h3>
    <p v-if="counterProposalId" class="muted">거절한 개정안을 불러왔어요.</p>
    <label>변경 유형<select v-model="form.requestKind">
      <option value="CHANGE">계약 범위 변경</option><option value="CORRECTION">기존 범위 오류 수정 (무상)</option>
    </select></label>
    <div v-if="aiReview?.result" class="fields">
      <p class="muted">AI 검토 의견 — {{ displayText(aiReview.result.explanation) }}</p>
      <label class="inline"><input type="checkbox" :checked="reviewedAiRunId === aiReview.aiRunId" @change="reviewedAiRunId = ($event.target as HTMLInputElement).checked ? aiReview.aiRunId : undefined"> 이 AI 검토 의견을 참고하여 직접 변경 조건을 작성했어요.</label>
    </div>
    <label>판단 사유<textarea v-model.trim="form.classificationReason" required maxlength="2000"></textarea></label>
    <h3><HelpTip label="변동 사항"><template #anchor>금액과 일정</template>달라지는 만큼만 적어 주세요. 줄어들면 숫자 앞에 -를 붙이고, 그대로라면 0을 입력하세요.</HelpTip></h3>
    <div class="change-delta">
    <label v-if="form.requestKind === 'CHANGE'">금액 변동 (원)<WonInput v-model="form.amountDeltaWon" :min="-999999999999999" /></label>
    <label>기간 변동 (일)<input v-model.number="form.durationDeltaDays" type="number" required></label>
    </div>

    <ContractImpact :before-amount="agreement.contract.amountWon" :before-days="agreement.contract.durationDays"
      :after-amount="previewAmount" :after-days="previewDays" before-label="현재 계약" after-label="개정안" />
    <label v-if="form.requestKind === 'CHANGE'" class="inline">
      <input v-model="editConditions" type="checkbox"> 검수 일정이나 지급 조건도 변경
    </label>
    <fieldset v-if="showConditions" class="fields">
      <legend>검수 일정과 지급 조건</legend>
      <label>검수 시작 조건<select v-model="conditions.reviewStartRule" required>
        <option value="SUBMISSION">납품 제출일</option><option value="ACCESS_CONFIRMED">납품 자료 열람 확인일</option>
        <option value="EXPLICIT_DATE">시작일 지정</option>
      </select></label>
      <label v-if="conditions.reviewStartRule === 'EXPLICIT_DATE'">검수 시작일<DateInput aria-label="검수 시작일" v-model="conditions.explicitReviewDate" type="date" required /></label>
      <label>검수 기간 (일)<input v-model.number="conditions.reviewDays" type="number" min="1" max="3650" required></label>
      <label>재검수 기간 (일)<input v-model.number="conditions.recheckDays" type="number" min="1" max="3650" required></label>
      <label>약정 지급일 (선택)<DateInput aria-label="약정 지급일 (선택)" v-model="conditions.paymentDueDate" type="date" /></label>
      <label>지급 조건<textarea v-model.trim="conditions.paymentClause" required maxlength="2000" rows="2"></textarea></label>
    </fieldset>
    <h3>바뀌는 작업 범위</h3>
    <fieldset v-for="(scope, index) in form.scopes" :key="scope.key" class="scope fields" :aria-label="'변경 항목 ' + (index + 1)">
      <div class="scope-title"><strong>변경 항목 {{ index + 1 }}</strong>
      <button class="remove-scope" type="button" :aria-label="(index + 1) + '번째 변경 항목 삭제'" @click="form.scopes.splice(index, 1)" title="항목 삭제"><Trash2 :size="17" aria-hidden="true" /> 삭제</button></div>
      <label>변경 대상<select v-model="scope.requirementId" :required="form.requestKind === 'CORRECTION'" @change="chooseItem(scope)">
        <option :value="null" :disabled="form.requestKind === 'CORRECTION'">{{ form.requestKind === 'CHANGE' ? '새 항목 추가' : '기존 항목 선택' }}</option>
        <option v-for="item in agreement.contract.items" :key="item.requirementId" :value="String(item.requirementId)"
                :disabled="scope.requirementId !== String(item.requirementId) && usedTargets.has(String(item.requirementId))">{{ displayText(item.name ?? item.title) }}</option>
      </select></label>
      <label>항목명<input v-model.trim="scope.title" required maxlength="160"></label>
      <label>구분<select v-model="scope.kind"><option v-for="(label, code) in kinds" :key="code" :value="code">{{ label }}</option></select></label>
      <label>범위<select v-model="scope.scopeType"><option value="INCLUDED">포함</option><option value="EXCLUDED">제외</option></select></label>
      <label>변경 후 내용<textarea v-model.trim="scope.text" required maxlength="2000"></textarea></label>
      <template v-if="scope.scopeType === 'INCLUDED'">
        <fieldset v-for="(check, checkIndex) in scope.criteria" :key="check.key" class="check fields">
          <legend>검수 기준 {{ checkIndex + 1 }}</legend>
          <label>확인 주체<select v-model="check.inspectorType">
            <option value="CLIENT">의뢰인</option><option value="DEVELOPER">개발자</option><option value="EXTERNAL_REPORT">외부 보고서</option>
          </select></label>
          <label>확인 방법<textarea v-model.trim="check.method" required maxlength="2000"></textarea></label>
          <label>예상 결과<textarea v-model.trim="check.expectedResult" required maxlength="2000"></textarea></label>
          <label>검수 환경<textarea v-model.trim="check.environmentNote" required maxlength="2000"></textarea></label>
          <button v-if="scope.criteria.length > 1" type="button" @click="scope.criteria.splice(checkIndex, 1)">이 기준 제거</button>
        </fieldset>
        <p v-if="scope.criteria.length > maxCriteria" class="error">이 항목의 검수 기준을 {{ maxCriteria }}개 이내로 조정해 주세요.</p>
        <button type="button" class="add-check" :disabled="scope.criteria.length >= maxCriteria" @click="scope.criteria.push(newCriterion())">+ 검수 기준 추가</button>
      </template>

    </fieldset>
    <button type="button" :disabled="form.scopes.length >= maxScopes" @click="form.scopes.push(newScope())">변경 항목 추가</button>
    <div class="actions">
      <button class="primary" type="submit" :disabled="!canSave">개정안 저장하고 전체 확인</button>
      <button type="button" @click="emit('cancel')">작성 취소</button>
    </div>
  </form>
</template>

<style scoped>
fieldset { min-width: 0; margin: 0; border: 1px solid var(--border); border-radius: 8px; padding: .8rem; }
legend { font-weight: 650; }
label { display: grid; gap: .4rem; }
label.inline { display: flex; align-items: center; }
select, input:not([type=checkbox]), textarea { width: 100%; min-width: 0; padding: .6rem; font: inherit; }
.check { background: var(--soft); }
button { justify-self: start; }
.team-app .revision-editor .scope > .add-check { justify-self:start; border:1px dashed #a8b4c1; background:white; color:#293a51; }
.team-app .revision-editor .scope { gap:15px; }
.team-app .revision-editor .check.fields { padding:18px; gap:14px; }
.scope-title { display:flex; align-items:center; justify-content:space-between; gap:12px; }
.team-app .scope-title .remove-scope { display:inline-flex; align-items:center; gap:6px; margin:0; padding:7px 10px; background:white; color:var(--red-text); font-size:14px; }
</style>

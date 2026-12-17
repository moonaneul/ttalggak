<script setup lang="ts">
import { computed, reactive } from 'vue'
import type { Agreement, ChangeCriterionInput, ChangeDraftInput, ChangeScopeInput } from './change-api'
import { environmentNote } from './contract-format'

const props = defineProps<{ agreement: Agreement }>()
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

const form = reactive<Omit<ChangeDraftInput, 'patches'> & { scopes: ScopeForm[] }>({
  requestKind: 'CHANGE', classificationReason: '', amountDeltaWon: 0, durationDeltaDays: 0, scopes: [newScope()],
})
const usedTargets = computed(() => new Set(form.scopes.map(scope => scope.requirementId)))
const tooManyCriteria = computed(() => form.scopes.some(scope => scope.scopeType === 'INCLUDED' && scope.criteria.length > maxCriteria))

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
  if (tooManyCriteria.value) return
  const { requestKind, classificationReason, amountDeltaWon, durationDeltaDays } = form
  emit('save', {
    requestKind, classificationReason, amountDeltaWon: requestKind === 'CORRECTION' ? 0 : amountDeltaWon, durationDeltaDays,
    patches: form.scopes.map(scope => ({
      requirementId: scope.requirementId, title: scope.title, text: scope.text, kind: scope.kind, scopeType: scope.scopeType,
      criteria: scope.scopeType === 'EXCLUDED' ? [] : scope.criteria.map(({ key, ...criterion }) => criterion),
    })),
  })
}
</script>

<template>
  <form class="fields" @submit.prevent="save">
    <label>변경 유형<select v-model="form.requestKind">
      <option value="CHANGE">계약 범위 변경</option><option value="CORRECTION">기존 범위 오류 수정 (무상)</option>
    </select></label>
    <label>판단 사유<textarea v-model.trim="form.classificationReason" required maxlength="2000"></textarea></label>
    <label v-if="form.requestKind === 'CHANGE'">금액 증감 (원, 감액은 음수)<input v-model.number="form.amountDeltaWon" type="number" required></label>
    <label>기간 증감 (일, 단축은 음수)<input v-model.number="form.durationDeltaDays" type="number" required></label>
    <fieldset v-for="(scope, index) in form.scopes" :key="scope.key" class="scope fields">
      <legend>변경 항목 {{ index + 1 }}</legend>
      <label>변경 대상<select v-model="scope.requirementId" :required="form.requestKind === 'CORRECTION'" @change="chooseItem(scope)">
        <option :value="null" :disabled="form.requestKind === 'CORRECTION'">{{ form.requestKind === 'CHANGE' ? '새 항목 추가' : '기존 항목 선택' }}</option>
        <option v-for="item in agreement.contract.items" :key="item.requirementId" :value="String(item.requirementId)"
                :disabled="scope.requirementId !== String(item.requirementId) && usedTargets.has(String(item.requirementId))">{{ item.name ?? item.title }}</option>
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
        <button type="button" :disabled="scope.criteria.length >= maxCriteria" @click="scope.criteria.push(newCriterion())">검수 기준 추가</button>
      </template>
      <button v-if="form.scopes.length > 1" type="button" @click="form.scopes.splice(index, 1)">이 변경 항목 제거</button>
    </fieldset>
    <button type="button" :disabled="form.scopes.length >= maxScopes" @click="form.scopes.push(newScope())">변경 항목 추가</button>
    <div class="actions">
      <button class="primary" type="submit" :disabled="tooManyCriteria">개정안 저장하고 전체 확인</button>
      <button type="button" @click="emit('cancel')">작성 취소</button>
    </div>
  </form>
</template>

<style scoped>
fieldset { min-width: 0; margin: 0; border: 1px solid var(--border); border-radius: 8px; padding: .8rem; }
legend { font-weight: 650; }
label { display: grid; gap: .4rem; }
select, input, textarea { width: 100%; min-width: 0; padding: .6rem; font: inherit; }
.check { background: var(--soft); }
button { justify-self: start; }
</style>

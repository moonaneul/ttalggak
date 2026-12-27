<script setup lang="ts">
import { displayText } from "./display-label"
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { environmentNote, labels } from './contract-format'
import ContractImpact from './ContractImpact.vue'
import { getVersion, listVersions, type Proposal } from './intake-api'
import type { ConfirmedVersion, ContractSnapshot } from './contract-types'

const props = defineProps<{ revision: Proposal | ConfirmedVersion; agreement?: ConfirmedVersion }>()
const before = ref<ConfirmedVersion>()
const loading = ref(false)
const error = ref(false)
let active = true
onBeforeUnmount(() => { active = false })

const change = computed(() => props.revision.contract.terms.change)
const confirmedVersion = computed(() => 'versionNo' in props.revision ? props.revision.versionNo : undefined)
const revisionLabel = computed(() => confirmedVersion.value ? `확정 계약 v${confirmedVersion.value}` : '개정안')
const resultLabel = computed(() => {
  if (confirmedVersion.value || ('status' in props.revision && props.revision.status === 'APPROVED')) return '확정된 변경 조건'
  if ('status' in props.revision && props.revision.basisCurrent && props.revision.status === 'PENDING') return '양측 동의 시 적용'
  return '제안 당시 조건'
})
const kinds: Record<string, string> = { FUNCTION: '기능', QUALITY: '품질', DELIVERABLE: '납품물' }
const scheduleFields = {
  reviewStartRule: '검수 시작 조건', explicitReviewDate: '검수 시작일', reviewDays: '검수 기간 (일)', recheckDays: '재검수 기간 (일)',
} as const
type ReviewCheck = { inspector: string; required: boolean; method: string; expected: string; environment: string }

function scheduleConditions(contract: ContractSnapshot) {
  const dates = Object.entries(scheduleFields).map(([key, label]) => {
    const value = contract.scheduleAndReview[key]
    return { label, value: value == null ? null : labels[value] ?? String(value) }
  })
  return [...dates,
    { label: '약정 지급일', value: contract.payments[0]?.dueDate ?? null },
    { label: '지급 조건', value: contract.terms.supplement?.paymentClause ?? contract.payments[0]?.conditionText ?? null },
  ]
}

const conditionChanges = computed(() => {
  if (!before.value) return []
  const previous = scheduleConditions(before.value.contract)
  return scheduleConditions(props.revision.contract).flatMap(({ label, value }, index) => {
    const oldValue = previous[index].value
    return oldValue === value ? [] : [{ label, previous: oldValue, next: value }]
  })
})

function scopeByRequirement(contract: ContractSnapshot) {
  const checks = new Map<string, ReviewCheck[]>()
  for (const criterion of contract.criteria) {
    const { inspectorType, method, expectedResult, environmentJson, isRequired } = criterion
    const list = checks.get(criterion.requirementId) ?? []
    list.push({ inspector: labels[inspectorType] ?? inspectorType, required: isRequired, method,
      expected: expectedResult, environment: environmentNote(environmentJson) })
    checks.set(criterion.requirementId, list)
  }
  return new Map(contract.items.map(item => [item.requirementId, {
    title: item.title ?? item.name,
    description: item.description,
    kind: item.kind,
    scope: item.scopeType,
    checks: checks.get(item.requirementId)?.sort((a, b) => JSON.stringify(a).localeCompare(JSON.stringify(b))) ?? [],
  }]))
}

const changes = computed(() => {
  if (!before.value) return []
  const oldItems = scopeByRequirement(before.value.contract)
  const newItems = scopeByRequirement(props.revision.contract)
  const ids = new Set([...newItems.keys(), ...oldItems.keys()])
  return [...ids].flatMap(id => {
    const previous = oldItems.get(id)
    const next = newItems.get(id)
    if (JSON.stringify(previous) === JSON.stringify(next)) return []
    const label = !next ? '삭제' : next.scope === 'EXCLUDED' && previous?.scope !== 'EXCLUDED' ? '제외' : !previous ? '추가' : '변경'
    return [{ id, previous, next, label, descriptionChanged: previous?.description !== next?.description, checksChanged: JSON.stringify(previous?.checks ?? []) !== JSON.stringify(next?.checks ?? []) }]
  })
})

const counts = computed(() => ['추가', '변경', '제외', '삭제'].map(label => ({ label, count: changes.value.filter(item => item.label === label).length })).filter(item => item.count > 0))

async function load() {
  const basis = change.value
  if (!basis || loading.value) return
  const workspace = props.revision.workspaceId
  const { baseRevisionId, baseSnapshotHash } = basis
  function matches(version: ConfirmedVersion) {
    return version.workspaceId === workspace && version.revisionId === baseRevisionId
      && version.snapshotHash === baseSnapshotHash
      && (confirmedVersion.value === undefined || version.versionNo < confirmedVersion.value)
  }
  error.value = false
  if (props.agreement && matches(props.agreement)) {
    before.value = props.agreement
    return
  }
  loading.value = true
  try {
    let cursor: string | null = null
    const seenCursors = new Set<string>()
    do {
      const page = await listVersions(workspace, cursor)
      if (!active) return
      if (page.workspaceId !== workspace) throw new Error('Unexpected workspace')
      const match = page.items.find(item => item.revisionId === baseRevisionId && item.snapshotHash === baseSnapshotHash)
      if (match) {
        const version = await getVersion(workspace, match.versionNo)
        if (!active) return
        if (!matches(version) || version.versionNo !== match.versionNo) throw new Error('Unexpected contract version')
        before.value = version
        return
      }
      cursor = page.nextCursor
      if (cursor) {
        if (seenCursors.has(cursor)) throw new Error('Repeated version cursor')
        seenCursors.add(cursor)
      }
    } while (cursor)
    error.value = true
  } catch {
    if (active) error.value = true
  } finally {
    if (active) loading.value = false
  }
}

onMounted(load)
</script>

<template>
  <section v-if="change" class="comparison fields" :aria-label="revisionLabel + ' 변경 내용'">
    <h3>{{ confirmedVersion ? revisionLabel + '에 반영된 변경' : (change.requestKind === 'CORRECTION' ? '오류 수정' : '변경 제안') }}</h3>
    <p>{{ change.classificationReason }}</p>
    <p v-if="loading" class="muted" role="status">기준 계약을 불러오는 중…</p>
    <div v-else-if="error" class="fields">
      <p role="alert">비교에 필요한 기준 계약을 확인할 수 없어요.</p>
      <button type="button" @click="load">기준 계약 다시 불러오기</button>
    </div>
    <template v-else-if="before">
      <ContractImpact :before-amount="before.contract.amountWon" :before-days="before.contract.durationDays"
        :after-amount="revision.contract.amountWon" :after-days="revision.contract.durationDays"
        :before-label="`기준 확정 계약 v${before.versionNo}`" :after-label="resultLabel" />
      <RouterLink v-if="confirmedVersion" class="text-link"
        :to="{ name: 'contract-copy', params: { workspaceId: revision.workspaceId, version: before.versionNo } }">
        비교 기준인 확정 계약 v{{ before.versionNo }} 보기
      </RouterLink>
      <template v-if="conditionChanges.length">
        <h4>확정 계약 v{{ before.versionNo }} 기준 검수·지급 변경</h4>
        <article v-for="item in conditionChanges" :key="item.label" class="change-item fields">
          <strong>{{ item.label }}</strong>
          <div class="change-columns">
            <div class="change-side fields"><small>기존 계약</small><p class="scope-description">{{ item.previous ?? '미지정' }}</p></div>
            <div class="change-side fields"><small>{{ revisionLabel }}</small><p class="scope-description">{{ item.next ?? '미지정' }}</p></div>
          </div>
        </article>
      </template>
      <div class="change-summary"><h4>바뀐 작업·검수 항목</h4><span class="badge">{{ changes.length }}개</span>
        <span v-for="item in counts" :key="item.label" class="change-badge" :data-kind="item.label">{{ item.label }} {{ item.count }}건</span>
      </div>
      <p v-if="!changes.length" class="muted">작업 범위와 항목별 검수 기준은 기존 계약과 같아요.</p>
      <article v-for="item in changes" :key="item.id" class="change-item fields">
        <div class="item-heading"><span class="change-badge" :data-kind="item.label">{{ item.label }}</span><strong>{{ displayText(item.next?.title ?? item.previous?.title) }}</strong><small v-if="item.checksChanged">검수 기준 변경</small></div>
        <div class="change-columns">
          <div v-for="[heading, side] in [['기존 계약', item.previous], [revisionLabel, item.next]] as const"
               v-show="side" :key="heading" class="change-side fields">
            <template v-if="side">
              <small>{{ heading }}</small>
              <p>{{ displayText(side.title) }} · {{ labels[side.scope] }}<template v-if="side.kind"> · {{ kinds[side.kind] ?? side.kind }}</template></p>
              <p class="scope-description">{{ displayText(side.description) }}</p>
              <details v-if="side.checks.length" :open="item.checksChanged && !item.descriptionChanged">
                <summary>검수 기준 {{ side.checks.length }}개</summary>
                <ul><li v-for="(check, index) in side.checks" :key="index">
                  <p>{{ check.inspector }} · {{ check.required ? '필수' : '선택' }}</p>
                  <p>방법 {{ check.method }}</p>
                  <p>예상 결과 {{ check.expected }}</p>
                  <p v-if="check.environment">환경 {{ check.environment }}</p>
                </li></ul>
              </details>
            </template>
          </div>
        </div>
      </article>
    </template>
  </section>
</template>

<style scoped>
.comparison { border-bottom: 1px solid var(--border); padding-bottom: 1rem; }
h3, h4, p, ul { margin: 0; }
.change-item { border: 1px solid var(--border); border-radius: 8px; padding: .8rem; }
.change-columns { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 15rem), 1fr)); gap: .65rem; }
.change-side { background: var(--soft); border-radius: 6px; padding: .65rem .75rem; }
.scope-description { white-space: pre-wrap; overflow-wrap: anywhere; }
.change-side ul { overflow-wrap: anywhere; padding-left: 1.1rem; }
small { color: var(--muted); }
.change-summary, .item-heading { display: flex; align-items: center; flex-wrap: wrap; gap: 7px; }
.change-badge { display: inline-flex; border-radius: 5px; padding: 4px 8px; background: var(--soft); color: var(--muted); font-size: 12px; font-weight: 700; }
.change-badge[data-kind="추가"] { background: var(--green-soft); color: var(--green-text); }
.change-badge[data-kind="변경"] { background: var(--yellow-soft); color: var(--yellow-text); }
.change-badge:is([data-kind="제외"], [data-kind="삭제"]) { background: var(--red-soft); color: var(--red-text); }
.change-side details { font-size: 13px; }
.change-side details[open] > summary { margin-bottom: 8px; }
</style>

<script setup lang="ts">
import { displayText } from "./display-label"
import { computed, ref } from 'vue'
import { listDeliveries, listInspections, type Delivery, type Inspection } from './change-api'
import type { ConfirmedVersion } from './contract-types'
import { developerCheckLabels, inspectionStatusLabels } from './contract-format'
import DeliveryCheckDetails from './DeliveryCheckDetails.vue'

const props = defineProps<{ agreement: ConfirmedVersion }>()
const deliveries = ref<Delivery[]>([])
const inspections = ref<Inspection[]>([])
const deliveryCursor = ref<string | null>(null)
const inspectionCursor = ref<string | null>(null)
const opened = ref(false)
const loaded = ref(false)
const loading = ref(false)
const error = ref('')
const { workspaceId, revisionId } = props.agreement
const date = new Intl.DateTimeFormat('ko-KR', { dateStyle: 'medium', timeStyle: 'short', timeZone: 'Asia/Seoul' })
const criterionTitles = computed(() => new Map(props.agreement.contract.criteria.map(criterion => {
  const item = props.agreement.contract.items.find(row => row.requirementId === criterion.requirementId)
  return [criterion.id, item?.name ?? item?.title ?? '검수 기준 ' + criterion.id]
})))

async function load(kind: 'all' | 'deliveries' | 'inspections' = 'all') {
  if (loading.value) return
  loading.value = true
  error.value = ''
  try {
    const [deliveryPage, inspectionPage] = await Promise.all([
      kind !== 'inspections' ? listDeliveries(workspaceId, kind === 'all' ? undefined : deliveryCursor.value ?? undefined, revisionId) : null,
      kind !== 'deliveries' ? listInspections(workspaceId, kind === 'all' ? undefined : inspectionCursor.value ?? undefined, revisionId) : null,
    ])
    if (deliveryPage?.items.some(row => row.workspaceId !== workspaceId || row.revisionId !== revisionId || !row.submittedAt)
      || inspectionPage?.items.some(row => row.workspaceId !== workspaceId || row.revisionId !== revisionId)) {
      throw new Error('계약 내용과 다른 작업 기록')
    }
    if (deliveryPage) {
      deliveries.value = kind === 'all' ? deliveryPage.items : [...deliveries.value, ...deliveryPage.items]
      deliveryCursor.value = deliveryPage.nextCursor
    }
    if (inspectionPage) {
      inspections.value = kind === 'all' ? inspectionPage.items : [...inspections.value, ...inspectionPage.items]
      inspectionCursor.value = inspectionPage.nextCursor
    }
    loaded.value = true
  } catch {
    error.value = '이 계약의 납품·검수 기록을 불러오지 못했어요. 다시 시도해 주세요.'
  } finally {
    loading.value = false
  }
}

function toggle(event: Event) {
  opened.value = (event.target as HTMLDetailsElement).open
  if (opened.value && !loaded.value) void load()
}
</script>

<template>
  <details class="agreement-work-history" @toggle="toggle">
    <summary>납품·검수 기록 <span class="badge">계약 {{ agreement.versionNo }}차</span></summary>
    <div v-if="opened" class="fields">
      <p v-if="loading" role="status">기록을 불러오는 중…</p>
      <p v-if="error" role="alert" class="error">{{ error }}</p>
      <button v-if="error" type="button" :disabled="loading" @click="load()">다시 불러오기</button>
      <template v-if="loaded">
        <h3>납품 기록</h3>
        <p v-if="!deliveries.length" class="muted">이 계약에 따라 납품한 결과물이 없어요.</p>
        <article v-for="row in deliveries" :key="row.deliveryId" class="fields record">
          <strong>납품본 #{{ row.deliveryNo }} · {{ displayText(row.releaseRef) }}</strong>
          <p v-if="row.submittedAt">제출 {{ date.format(new Date(row.submittedAt)) }}</p>
          <p class="note">{{ displayText(row.notes) }}</p>
          <ul v-if="row.artifacts.length">
            <li v-for="artifact in row.artifacts" :key="artifact.artifactId">
              <a v-if="/^https?:\/\//i.test(artifact.url)" :href="artifact.url" target="_blank" rel="noopener noreferrer">{{ displayText(artifact.label) }}</a>
              <span v-else>{{ displayText(artifact.label) }}</span>
            </li>
          </ul>
          <details v-if="row.checks.length">
            <summary>항목별 자체 확인 기록</summary>
            <ul>
              <li v-for="check in row.checks" :key="check.criterionId">
                {{ criterionTitles.get(check.criterionId) ?? '검수 기준 ' + check.criterionId }} — {{ developerCheckLabels[check.result] }}
                <p class="note">{{ displayText(check.evidence) }}</p>
                <DeliveryCheckDetails v-if="check.verification" :verification="check.verification" :artifacts="row.artifacts" />
              </li>
            </ul>
          </details>
        </article>
        <button v-if="deliveryCursor" type="button" :disabled="loading" @click="load('deliveries')">이전 납품 더 보기</button>
        <h3>검수 기록</h3>
        <p v-if="!inspections.length" class="muted">이 계약의 검수 기록이 없어요.</p>
        <article v-for="row in inspections" :key="row.inspectionId" class="fields record">
          <strong>{{ row.attemptNo }}차 검수 · {{ inspectionStatusLabels[row.status] ?? row.status }}</strong>
          <span>납품본 #{{ row.delivery.deliveryNo }} · {{ displayText(row.delivery.releaseRef) }}</span>
          <RouterLink :to="{ name: 'projects', query: { workspace: workspaceId, inspection: row.inspectionId } }" class="text-link">검수 상세 기록 보기</RouterLink>
        </article>
        <button v-if="inspectionCursor" type="button" :disabled="loading" @click="load('inspections')">이전 검수 더 보기</button>
      </template>
    </div>
  </details>
</template>

<style scoped>
.agreement-work-history { padding: .75rem; border: 1px solid var(--border); border-radius: 8px; }
.agreement-work-history[open] > summary { margin-bottom: .75rem; }
.record { border-bottom: 1px solid var(--border); padding-bottom: .75rem; }
.note { white-space: pre-wrap; overflow-wrap: anywhere; }
.team-app .agreement-work-history { margin-top:18px; padding:20px 24px; border-radius:14px; background:var(--soft); }
.agreement-work-history summary { font-size:18px; font-weight:750; cursor:pointer; }
.agreement-work-history .badge { margin-left:8px; background:white; }
.agreement-work-history .record { border:0; background:white; border-radius:12px; padding:18px; }
</style>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { Printer } from 'lucide-vue-next'
import ContractPreview from '../ContractPreview.vue'
import AgreementWorkHistory from '../AgreementWorkHistory.vue'
import RevisionComparison from '../RevisionComparison.vue'
import { getVersion, type ConfirmedVersion } from '../intake-api'
import { ApiError } from '../session-api-client'

const props = defineProps<{ workspaceId: string; version: string }>()
const contract = ref<ConfirmedVersion>()
const error = ref('')
const loading = ref(false)
const comparisonOpen = ref(false)
const versionNo = Number(props.version)

async function load() {
  if (loading.value) return
  contract.value = undefined
  comparisonOpen.value = false
  error.value = ''
  if (!Number.isInteger(versionNo) || versionNo < 1 || versionNo > 2147483647) {
    error.value = '계약 버전을 확인해 주세요.'
    return
  }
  loading.value = true
  try {
    const result = await getVersion(props.workspaceId, versionNo)
    if (result.workspaceId !== props.workspaceId || result.versionNo !== versionNo) {
      error.value = '요청한 계약 버전을 확인할 수 없어요.'
      return
    }
    contract.value = result
  } catch (cause) {
    error.value = cause instanceof ApiError && [403, 404].includes(cause.status)
      ? '이 계약 사본을 열 수 없어요.'
      : '확정 계약을 불러오지 못했어요. 다시 시도해 주세요.'
  } finally {
    loading.value = false
  }
}

function printCopy() {
  if (contract.value) window.print()
}
onMounted(load)
</script>

<template>
  <div class="contract-copy">
    <header class="page-head">
      <h1>확정 계약 사본</h1>
      <div class="actions copy-controls">
        <RouterLink :to="{ name: 'projects', query: { workspace: workspaceId, section: 'contract' } }" class="button-link">
          프로젝트 계약
        </RouterLink>
        <button v-if="contract" type="button" class="primary" @click="printCopy">
          <Printer :size="16" aria-hidden="true" /> 인쇄 / PDF 저장
        </button>
      </div>
    </header>
    <p v-if="loading" role="status">계약 사본을 불러오는 중…</p>
    <div v-if="error" class="panel">
      <p role="alert">{{ error }}</p>
      <button type="button" @click="load">다시 시도</button>
    </div>
    <article v-if="contract" class="panel fields">
      <p class="muted">프로젝트 #{{ contract.workspaceId }} · 딸깍에 기록된 확정 내용과 계정별 동의 기록</p>
      <details v-if="contract.contract.terms.change" class="copy-comparison" @toggle="comparisonOpen = ($event.target as HTMLDetailsElement).open">
        <summary>이 버전에서 바뀐 내용 보기</summary>
        <RevisionComparison v-if="comparisonOpen" :revision="contract" />
      </details>
      <ContractPreview :proposal="contract" copy />
      <AgreementWorkHistory class="copy-work-history" :key="contract.revisionId" :agreement="contract" />
    </article>
  </div>
</template>

<style scoped>
.contract-copy { max-width: 900px; margin-inline: auto; overflow-wrap: anywhere; }
.copy-controls button { display: inline-flex; align-items: center; gap: 7px; }
.copy-comparison { padding: .75rem; border: 1px solid var(--border); border-radius: 8px; }
.copy-comparison[open] > summary { margin-bottom: .75rem; }

@media print {
  :global(.team-app:has(.contract-copy) :is(.skip, .environment-note, .app-header, .app-nav)) { display: none; }
  :global(.team-app:has(.contract-copy) .app-layout) { display: block; }
  :global(.team-app:has(.contract-copy) .app-content) { min-height: 0; padding: 0; }
  .contract-copy :deep(.contract-source), .copy-controls, .copy-comparison, .copy-work-history { display: none; }
  .contract-copy .panel { border: 0; padding: 0; background: white; color: black; }
  .contract-copy :deep(:is(h2, h3, dt)) { break-after: avoid; }
}
</style>

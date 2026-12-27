<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { getVersion, listVersions, type ConfirmedVersion, type VersionSummary } from './intake-api'
import { won, signedWon, signedDays } from './contract-format'
import ContractPreview from './ContractPreview.vue'
import AgreementWorkHistory from './AgreementWorkHistory.vue'
import RevisionComparison from './RevisionComparison.vue'

const props = defineProps<{ workspace: string; currentId: string; busy: boolean }>()
defineEmits<{ refresh: [] }>()
const items = ref<VersionSummary[]>([])
const cursor = ref<string | null>(null)
const detail = ref<ConfirmedVersion | null>(null)
const open = ref(true)
const loading = ref(false)
const changed = ref(false)
const error = ref('')
const date = new Intl.DateTimeFormat('ko-KR', { dateStyle: 'medium', timeStyle: 'short', timeZone: 'Asia/Seoul' })

async function load(more = false) {
  if (loading.value) return
  loading.value = true
  error.value = ''
  try {
    const page = await listVersions(props.workspace, more ? cursor.value : null)
    if (page.workspaceId !== props.workspace || page.currentRevisionId !== props.currentId) {
      changed.value = true
      detail.value = null
      return
    }
    items.value = more ? [...items.value, ...page.items] : page.items
    cursor.value = page.nextCursor
  } catch {
    error.value = '확정 계약 목록을 불러오지 못했어요. 다시 시도해 주세요.'
  } finally {
    loading.value = false
  }
}

async function inspect(item: VersionSummary) {
  if (loading.value) return
  const close = detail.value?.revisionId === item.revisionId
  detail.value = null
  error.value = ''
  if (close) return
  loading.value = true
  try {
    const version = await getVersion(props.workspace, item.versionNo)
    if (version.workspaceId !== props.workspace || version.revisionId !== item.revisionId ||
        version.versionNo !== item.versionNo || version.snapshotHash !== item.snapshotHash) {
      changed.value = true
      return
    }
    detail.value = version
  } catch {
    error.value = '해당 버전의 계약과 동의 기록을 확인할 수 없어요.'
  } finally {
    loading.value = false
  }
}

function previous(item: VersionSummary) {
  return items.value.find(version => version.versionNo === item.versionNo - 1)
}
function delta(item: VersionSummary) {
  const prior = previous(item)
  return prior ? `${signedWon(item.amountWon - prior.amountWon)} · ${signedDays(item.durationDays - prior.durationDays)}` : item.versionNo === 1 ? '최초 계약' : ''
}
onMounted(() => load())
function toggle() {
  open.value = !open.value
  detail.value = null
  if (open.value) void load()
}
</script>

<template>
  <div class="versions">
    <button type="button" :aria-expanded="open" :disabled="loading || busy" @click="toggle">
      {{ open ? '확정 계약 이력 접기' : '확정 계약 이력 펼치기' }}
    </button>
    <section v-if="open" aria-label="확정 계약 이력">
      <p v-if="loading" role="status">계약을 확인하고 있어요.</p>
      <p v-if="error" role="alert">{{ error }}</p>
      <template v-if="changed">
        <p role="alert">계약 정보가 바뀌었어요. 현행 계약을 다시 확인해 주세요.</p>
        <button type="button" :disabled="busy" @click="$emit('refresh')">현행 계약 다시 불러오기</button>
      </template>
      <template v-else>
        <p>양측이 동의한 계약만 표시됩니다. 이전 계약은 열람만 할 수 있어요.</p>
        <ol class="version-list">
          <li v-for="item in items" :key="item.revisionId" :class="{ 'current-version': item.revisionId === currentId }">
            <div class="version-row"><div class="version-name"><strong>v{{ item.versionNo }}</strong><span class="badge" :data-state="item.revisionId === currentId ? 'COMPLETE' : undefined">{{ item.revisionId === currentId ? '현재 확정' : '이전 계약' }}</span><time :datetime="item.confirmedAt">{{ date.format(new Date(item.confirmedAt)) }} 확정</time></div>
            <div class="version-money"><strong>{{ won(item.amountWon) }}</strong><small>작업 기간 {{ item.durationDays }}일</small><small v-if="delta(item)">{{ delta(item) }}</small></div>
            <button type="button" :disabled="loading || busy" :aria-expanded="detail?.revisionId === item.revisionId"
              @click="inspect(item)">v{{ item.versionNo }} {{ detail?.revisionId === item.revisionId ? '닫기' : '변경·원문 보기' }}</button></div>
            <article v-if="detail?.revisionId === item.revisionId">
              <RevisionComparison v-if="detail.contract.terms.change" :key="detail.snapshotHash" :revision="detail" />
              <ContractPreview :proposal="detail" />
              <AgreementWorkHistory :key="detail.revisionId" :agreement="detail" />
              <RouterLink :to="{ name: 'contract-copy', params: { workspaceId: workspace, version: item.versionNo } }" class="text-link">
                v{{ item.versionNo }} 계약 사본 보기
              </RouterLink>
            </article>
          </li>
        </ol>
        <button v-if="cursor" type="button" :disabled="loading || busy" @click="load(true)">이전 버전 더 보기</button>
        <button v-else-if="error && !items.length" type="button" :disabled="loading" @click="load()">다시 시도</button>
      </template>
    </section>
  </div>
</template>

<style scoped>
.versions, section, li, article { display: grid; min-width: 0; gap: .6rem; overflow-wrap: anywhere; }
ol, p { margin: 0; padding: 0; }
.version-list { list-style: none; display: grid; gap: 7px; }
li { padding: 12px; border: 1px solid var(--border); border-radius: 9px; }
li.current-version { border-color: var(--accent); background: var(--accent-soft); }
.version-row { display: grid; grid-template-columns: minmax(0,1fr) minmax(0,1fr) auto; gap: 10px; align-items: center; }
.version-name, .version-money { display: flex; flex-wrap: wrap; align-items: baseline; gap: 5px 8px; min-width: 0; }
.version-name time { flex-basis: 100%; }
.version-money { display: grid; gap: 3px; }
.version-money strong { font-size: 18px; font-variant-numeric: tabular-nums; }
.version-money small { color: var(--muted); }
@media(max-width: 640px) { .version-row { grid-template-columns: minmax(0,1fr) minmax(0,1fr); } .version-row button { grid-column: 1/-1; justify-self: start; } }
article { padding: .9rem; border-radius: .65rem; background: var(--canvas); }
time { color: var(--muted); font-size: .9rem; }
</style>

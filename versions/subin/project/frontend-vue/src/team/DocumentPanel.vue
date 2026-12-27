<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, useId, watch } from 'vue'
import { FileText } from 'lucide-vue-next'
import { canExtract, downloadDocument, listDocuments, shareDocument, uploadDocument } from './document-api'
import type { AttachedDocument, DocumentScope } from './document-api'
import { ApiError, onSessionCleared } from './session-api-client'
import DocumentExtraction from './DocumentExtraction.vue'

const props = defineProps<{ scope: DocumentScope; targetId: string; uploadDisabled?: boolean; standalone?: boolean }>()
const workspace = computed(() => props.scope === 'workspace')
const documents = ref<AttachedDocument[]>([])
const extractionId = ref<string>()
const pageCursors = new Map<string, string | null>()
const revokeNoticeId = useId()
const cursor = ref<string | null>(null)
const file = ref<File>()
const ownerAiAllowed = ref(false)
const picker = ref<HTMLInputElement>()
const busy = ref(false)
const loaded = ref(false)
const error = ref('')
const status = ref('')
let idempotencyKey = ''
let active = true
let expanded = Boolean(props.standalone)
let refreshPending = false
onMounted(() => { if (props.standalone) void run(load) })
const unsubscribe = onSessionCleared(() => {
  refreshPending = false
  clearList()
})
onBeforeUnmount(() => { active = false; unsubscribe() })
watch(() => [props.scope, props.targetId, props.standalone], () => {
  clearList()
  expanded = Boolean(props.standalone)
  refreshPending = expanded && busy.value
  if (expanded && !busy.value) void run(load)
})

function closeExtraction(message = '') {
  extractionId.value = undefined
  if (message) {
    clearList()
    error.value = message
  }
}

function visibility(item: AttachedDocument) {
  if (!item.shareEnabled) return '나만 보기'
  return item.owned ? '상대에게 공유 중' : '상대가 공유함'
}

function selectFile(event: Event) {
  status.value = error.value = ''
  file.value = (event.target as HTMLInputElement).files?.[0]
  resetUploadKey()
}

function resetUploadKey() { idempotencyKey = file.value ? crypto.randomUUID() : '' }

function clearList() {
  extractionId.value = undefined
  pageCursors.clear()
  documents.value = []
  cursor.value = null
  loaded.value = false
}

function togglePanel(event: Event) {
  if (props.standalone) return
  expanded = (event.currentTarget as HTMLDetailsElement).open
  // A grant may have changed while the panel was closed, even during a request.
  refreshPending = expanded && busy.value
  if (!expanded) clearList()
  else if (!busy.value) void run(load)
}

async function run(action: () => Promise<void>, item?: AttachedDocument, revoking = false) {
  if (busy.value) return
  busy.value = true
  error.value = ''
  status.value = ''
  try { await action() }
  catch (e) {
    const completed = status.value
    status.value = ''
    if (e instanceof ApiError && e.status === 401) {
      clearList()
      error.value = '로그인 상태를 확인한 뒤 다시 시도해 주세요.'
    } else if (e instanceof ApiError && (e.status === 404 || (e.status === 403 && e.code !== 'CSRF_INVALID'))) {
      if (item) documents.value = documents.value.filter(row => row.documentId !== item.documentId)
      else clearList()
      error.value = item ? '이 파일을 더 이상 열 수 없어요. 목록을 새로고침해 주세요.' : '첨부 파일에 접근할 수 없어요. 권한을 확인해 주세요.'
    } else if (revoking && e instanceof ApiError && e.status === 409 && e.code === 'STATE_CONFLICT') {
      error.value = '확정본의 근거 문서는 공유를 해제할 수 없습니다. ‘목록 새로고침’을 눌러 공유 상태를 확인해 주세요.'
    } else if (e instanceof TypeError || e instanceof DOMException || (e instanceof ApiError && e.status >= 500)) {
      error.value = '지금은 첨부 파일을 확인할 수 없어요. 연결 상태를 확인하고 잠시 후 다시 시도해 주세요.'
    } else error.value = e instanceof Error ? e.message : '첨부 파일을 처리하지 못했어요.'
    if (completed) error.value = completed + ' 목록을 갱신하지 못했어요. 새로고침해서 확인해 주세요.'
  } finally {
    busy.value = false
    if (active && refreshPending) {
      refreshPending = false
      void run(load)
    }
  }
}

async function load(more = false) {
  if (!more) clearList()
  const after = more ? cursor.value : null
  const page = await listDocuments(props.scope, props.targetId, after)
  if (!active || !expanded || refreshPending) return
  for (const item of page.items) pageCursors.set(item.documentId, after)
  documents.value = more ? [...documents.value, ...page.items] : page.items
  cursor.value = page.nextCursor
  loaded.value = true
}

async function add() {
  const selected = file.value
  if (!selected) return
  status.value = error.value = ''
  if (selected.size === 0) {
    error.value = '빈 파일은 첨부할 수 없어요. 내용이 있는 PDF나 TXT를 다시 선택해 주세요.'
    return
  }
  if (selected.size > 10 * 1024 * 1024) {
    error.value = '파일은 최대 10MiB까지 첨부할 수 있어요. 더 작은 파일을 선택해 주세요.'
    return
  }
  await run(async () => {
    await uploadDocument(props.scope, props.targetId, selected, ownerAiAllowed.value, idempotencyKey)
    file.value = undefined
    ownerAiAllowed.value = false
    if (picker.value) picker.value.value = ''
    status.value = '나만 볼 수 있도록 파일을 첨부했어요.'
    await load()
  })
}

async function share(item: AttachedDocument, shared: boolean, aiAllowed = false) {
  if (extractionId.value === item.documentId) closeExtraction()
  await run(async () => {
    const updated = await shareDocument(item.documentId, props.targetId, shared, aiAllowed)
    documents.value = documents.value.map(row => row.documentId === item.documentId ? updated : row)
    if (item.shareEnabled === updated.shareEnabled) {
      status.value = updated.aiAllowed ? '이 프로젝트의 AI 사용을 허용했어요.' : '이 프로젝트의 AI 사용 허용을 해제했어요.'
    } else {
      status.value = updated.shareEnabled ? '프로젝트 상대에게 파일을 공유했어요.' : '파일 공유를 해제했어요.'
    }
  }, item, !shared)
}

async function download(item: AttachedDocument) {
  await run(async () => {
    const blob = await downloadDocument(item.documentId)
    if (!active) return
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = item.originalName
    document.body.append(link)
    link.click()
    link.remove()
    window.setTimeout(() => URL.revokeObjectURL(url), 60_000)
  }, item)
}
</script>

<template>
  <component :is="standalone ? 'section' : 'details'" class="document-panel" :class="{ panel: standalone }"
             @toggle="togglePanel">
    <h2 v-if="standalone">프로젝트 자료</h2>
    <summary v-else>{{ workspace ? '프로젝트 첨부 파일' : '의뢰 초안 첨부 파일' }}</summary>
    <p class="muted" v-if="!uploadDisabled">
      처음 올린 파일은 나만 볼 수 있어요.
      <template v-if="workspace">‘상대에게 공유’를 눌러 파일을 전달할 수 있어요. 공유한 뒤에도 프로젝트의 AI 사용은 별도로 허용해야 해요.</template>
    </p>
    <form v-if="!uploadDisabled" class="document-upload" @submit.prevent="add">
      <label>PDF 또는 UTF-8 TXT, 최대 10MiB
        <input ref="picker" type="file" accept=".pdf,.txt" :disabled="busy" @change="selectFile">
      </label>
      <p v-if="file" class="selected-name" role="status">선택한 파일 · {{ file.name }}</p>
      <label class="document-checkbox">
        <input v-model="ownerAiAllowed" type="checkbox" :disabled="busy" @change="resetUploadKey">
        파일의 AI 사용 허용
      </label>
      <button class="button primary" type="submit" :disabled="busy || !file">첨부하기</button>
    </form>
    <p v-if="busy" class="muted" role="status">첨부 파일을 처리하는 중…</p>
    <p v-if="error" role="alert" class="error">{{ error }}</p>
    <p v-if="status" role="status" class="message">{{ status }}</p>
    <p v-if="loaded && !error && !busy && !documents.length" class="muted">볼 수 있는 첨부 파일이 없어요.</p>
    <p v-if="workspace && documents.some(item => item.owned && item.shareEnabled)" :id="revokeNoticeId" class="muted">
      일반 파일은 공유를 해제해도 원본이 삭제되지 않아요. 상대방은 이 프로젝트에서 파일을 다시 내려받을 수 없어요.
      확정본의 근거로 보존되는 문서는 공유를 해제할 수 없어요.
    </p>
    <ul v-if="documents.length">
      <li v-for="item in documents" :key="item.documentId">
        <div class="document-info">
          <div><FileText :size="18" aria-hidden="true" /> <strong :id="'attachment-' + scope + '-' + targetId + '-' + item.documentId">{{ item.originalName }}</strong></div>
          <div class="document-meta">
            <small v-if="Number.isFinite(item.sizeBytes)">{{ item.sizeBytes.toLocaleString('ko-KR') }}바이트</small>
            <small v-if="item.uploadedAt">{{ new Date(item.uploadedAt).toLocaleDateString('ko-KR', { timeZone: 'Asia/Seoul' }) }}</small>
            <span class="badge" :class="{ shared: item.shareEnabled }">{{ visibility(item) }}</span>
            <small v-if="workspace && item.shareEnabled">{{ item.aiAllowed ? '프로젝트 AI 허용' : '프로젝트 AI 미허용' }}</small>
            <small v-if="workspace && item.owned && !item.ownerAiAllowed">파일의 AI 사용을 허용하지 않아 조건을 추출할 수 없어요.</small>
          </div>
        </div>
        <div class="file-actions" role="group" :aria-labelledby="'attachment-' + scope + '-' + targetId + '-' + item.documentId">
        <button class="button" type="button" :disabled="busy" @click="download(item)">다운로드</button>
        <button v-if="workspace && canExtract(item)" class="button" type="button" :disabled="busy"
          :aria-expanded="extractionId === item.documentId"
          @click="extractionId = extractionId === item.documentId ? undefined : item.documentId">
          {{ extractionId === item.documentId ? '후보 닫기' : '조건 후보 보기' }}
        </button>
        <button v-if="workspace && item.owned && (item.shareEnabled || !uploadDisabled)"
          :aria-describedby="item.shareEnabled ? revokeNoticeId : undefined"
          class="button" type="button" :disabled="busy" @click="share(item, !item.shareEnabled)">
          {{ item.shareEnabled ? '공유 해제' : '상대에게 공유' }}
        </button>
        <button v-if="workspace && item.owned && item.shareEnabled && item.ownerAiAllowed && !uploadDisabled"
          class="button" type="button" :disabled="busy" @click="share(item, true, !item.aiAllowed)">
          {{ item.aiAllowed ? '프로젝트 AI 허용 해제' : '프로젝트 AI 사용 허용' }}
        </button>
        </div>
        <DocumentExtraction v-if="workspace && extractionId === item.documentId && canExtract(item)"
          :key="targetId + ':' + item.documentId" :workspace-id="targetId" :item="item"
          :cursor="pageCursors.get(item.documentId) ?? null" @close="closeExtraction" />
      </li>
    </ul>
    <div class="document-actions">
      <button class="button" type="button" :disabled="busy" @click="run(load)">목록 새로고침</button>
      <button v-if="cursor" class="button" type="button" :disabled="busy" @click="run(() => load(true))">더 보기</button>
    </div>
  </component>
</template>

<style scoped>
.document-panel { border: 1px solid var(--line); background: var(--paper); border-radius: 13px; margin-block: 20px; padding: 16px 20px; overflow-wrap: anywhere; }
.document-panel > summary { cursor: pointer; font-weight: 650; }
.document-panel[open] > summary { border-bottom: 1px solid var(--line); padding-bottom: 12px; }
.document-panel > p { margin: 12px 0; }
.document-upload, .document-actions, .file-actions, li, .document-meta { display: flex; flex-wrap: wrap; align-items: center; gap: 10px; }
.document-upload { padding: 14px; border-radius: 10px; background: var(--soft); gap: 14px; align-items: end; margin: 14px 0; }
.document-upload label:first-child { flex: 1 1 250px; }
.document-upload input[type=file] { border-color: #71839e; max-width: 100%; padding: 8px; text-overflow: ellipsis; }
.selected-name { flex-basis:100%; min-width:0; overflow-wrap:anywhere; margin:0; }
.document-upload input::file-selector-button { border: 1px solid #71839e; border-radius: 6px; padding: 6px 10px; background: var(--soft); color: var(--ink); cursor: pointer; }
.document-upload .document-checkbox { padding-block: 10px; }
.document-panel ul { margin: 0; padding: 0; list-style: none; }
.document-panel li { gap: 14px; padding: 16px 0; border-bottom: 1px solid var(--line); }
.document-info { min-width: 0; flex: 1 1 240px; display: grid; gap: 6px; }
.document-meta small { font-size: 13px; }
.document-meta .shared { color: #166348; background: #e6f3ed; }
.document-actions { margin-top: 14px; }
@media (max-width: 640px) {
  .document-panel { padding: 14px; }
  .document-upload { gap: 10px; padding: 12px; }
  .document-upload label:first-child { flex-basis: 100%; }
  .file-actions { gap: 8px; }
  .file-actions button { padding: 8px 10px; }
}
</style>

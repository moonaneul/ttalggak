<script setup lang="ts">
import HelpTip from './HelpTip.vue'
import { computed, onBeforeUnmount, onMounted, ref, useId } from 'vue'
import { ApiError } from './session-api-client'
import { fileProblem } from './document-policy'
import { FileText, Lock, Paperclip } from 'lucide-vue-next'
import { downloadDocument, listDocuments, shareDocument, uploadDocument } from './document-api'
import type { AttachedDocument, DocumentScope } from './document-api'

const revokeNoticeId = useId()
const props = defineProps<{ scope: DocumentScope; targetId: string; uploadDisabled?: boolean; standalone?: boolean }>()
const fileDialog = ref<HTMLDialogElement>()
function openFiles() {
  fileDialog.value?.showModal()
  if (!loaded.value && !busy.value) void run(load)
}
const workspace = computed(() => props.scope === 'workspace')
const documents = ref<AttachedDocument[]>([])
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
onMounted(() => { if (props.standalone) void run(load) })
onBeforeUnmount(() => { active = false })

function visibility(item: AttachedDocument) {
  if (!item.shareEnabled) return '나만 보기'
  return item.owned ? '상대에게 공유 중' : '상대가 공유함'
}

function clearSelection() {
  file.value = undefined
  ownerAiAllowed.value = false
  if (picker.value) picker.value.value = ''
  idempotencyKey = ''
}
async function selectFile(event: Event) {
  const selected = (event.target as HTMLInputElement).files?.[0]
  if (!selected || busy.value) return
  clearSelection()
  await run(async () => {
    const issue = await fileProblem(selected).catch(() => '파일을 읽지 못했어요. 다시 선택해 주세요.')
    if (issue) { error.value = issue; return }
    file.value = selected
    resetUploadKey()
  })
}

function resetUploadKey() { idempotencyKey = file.value ? crypto.randomUUID() : '' }

async function run(action: () => Promise<void>, revoking = false) {
  if (busy.value) return
  busy.value = true
  error.value = ''
  status.value = ''
  try { await action() }
  catch (e) {
    if (revoking && e instanceof ApiError && e.status === 409 && e.code === 'STATE_CONFLICT') {
      error.value = '확정본의 근거 문서는 공유를 해제할 수 없습니다. ‘목록 새로고침’을 눌러 공유 상태를 확인해 주세요.'
    } else if (e instanceof ApiError && e.status === 409 && e.code === 'STATE_CONFLICT') {
      error.value = '다른 변경 사항이 있어요. ‘목록 새로고침’을 누른 뒤 다시 확인해 주세요.'
    } else if (e instanceof TypeError || (e instanceof ApiError && e.status >= 500)) {
      error.value = '지금은 첨부 파일을 확인할 수 없어요. 연결 상태를 확인하고 잠시 후 다시 시도해 주세요.'
    } else error.value = e instanceof ApiError && e.status === 429 && e.code !== 'RATE_LIMITED'
      ? '첨부 요청이 많아요. 잠시 후 다시 시도해 주세요.'
      : e instanceof Error ? e.message : '첨부 파일을 처리하지 못했어요.'
  }
  finally { busy.value = false }
}

async function load(more = false) {
  const page = await listDocuments(props.scope, props.targetId, more ? cursor.value : null)
  documents.value = more ? [...documents.value, ...page.items] : page.items
  cursor.value = page.nextCursor
  loaded.value = true
}

async function add() {
  const selected = file.value
  if (!selected) return
  await run(async () => {
    await uploadDocument(props.scope, props.targetId, selected, ownerAiAllowed.value, idempotencyKey)
    clearSelection()
    status.value = '파일을 첨부했어요. 지금은 나만 볼 수 있어요.'
    await load()
  })
}

async function share(item: AttachedDocument, shared: boolean, aiAllowed = false) {
  await run(async () => {
    const updated = await shareDocument(item.documentId, props.targetId, shared, aiAllowed)
    documents.value = documents.value.map(row => row.documentId === item.documentId ? updated : row)
    if (item.shareEnabled === updated.shareEnabled) {
      status.value = updated.aiAllowed ? '이 프로젝트에서 AI가 이 파일을 쓸 수 있어요.' : 'AI가 이 프로젝트에서 이 파일을 더 이상 사용하지 않아요.'
    } else {
      status.value = updated.shareEnabled ? '상대방과 파일을 공유했어요.' : '파일 공유를 해제했어요.'
    }
  }, item.shareEnabled && !shared)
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
  })
}
</script>

<template>
  <button v-if="!standalone" type="button" class="open-files" @click="openFiles">
    <Paperclip :size="16" aria-hidden="true" /> {{ workspace ? '프로젝트 자료' : '파일 첨부' }}
  </button>
  <component :is="standalone ? 'section' : 'dialog'" ref="fileDialog" class="document-panel" :class="standalone ? 'panel' : 'modal'" aria-label="첨부 자료">
    <div class="workflow-bar">
      <h2>{{ workspace ? '프로젝트 자료' : '의뢰 첨부 파일' }}
        <HelpTip v-if="!uploadDisabled" label="파일 공개 범위">
          {{ workspace ? '‘상대에게 공유’를 누르면 상대방도 파일을 볼 수 있어요.' : '첨부한 파일은 나만 볼 수 있어요.' }}
        </HelpTip>
      </h2>
      <button v-if="!standalone" type="button" @click="fileDialog?.close()">닫기</button>
    </div>
    <form v-if="!uploadDisabled" class="document-upload" @submit.prevent="add">
      <p class="file-limit">PDF · UTF-8 TXT <span>파일당 8바이트~10MB · 한 번에 1개</span></p>
      <div class="file-pick">
        <input ref="picker" type="file" hidden accept=".pdf,.txt" :disabled="busy" @change="selectFile">
        <button type="button" class="button" :disabled="busy" @click="picker?.click()">파일 선택</button>
        <HelpTip label="첨부 제한">계정당 1분에 최대 10회까지 올릴 수 있어요.</HelpTip>
        <span class="file-name" aria-live="polite">{{ file?.name || '선택한 파일 없음' }}</span>
        <button v-if="file" type="button" class="text-link" :disabled="busy" @click="clearSelection">선택 해제</button>
      </div>
      <div class="upload-privacy"><Lock :size="15" aria-hidden="true" /> 나만 보기
        <small>{{ workspace ? '첨부 후 공유할 파일을 선택할 수 있어요.' : '의뢰 초안에 올린 파일은 상대에게 보이지 않아요.' }}</small>
      </div>
      <label class="document-checkbox">
        <input v-model="ownerAiAllowed" type="checkbox" :disabled="busy" @change="resetUploadKey">
        AI가 이 파일을 사용하도록 허용
      </label>
      <button class="button" type="submit" :disabled="busy || !file">첨부하기</button>
    </form>
    <p v-if="error" class="error" role="alert">{{ error }}</p>
    <p v-if="status" role="status">{{ status }}</p>
    <p v-if="busy && !loaded" class="muted" role="status">첨부 파일을 불러오는 중…</p>
    <p v-if="loaded && !documents.length" class="muted">볼 수 있는 첨부 파일이 없어요.</p>
    <p v-if="workspace && documents.some(item => item.owned && item.shareEnabled)" :id="revokeNoticeId" class="muted">
      일반 파일은 공유를 해제해도 원본이 삭제되지 않아요. 상대방은 이 프로젝트에서 파일을 다시 내려받을 수 없어요.
      확정본의 근거로 보존되는 문서는 공유를 해제할 수 없어요.
    </p>
    <ul v-if="documents.length">
      <li v-for="item in documents" :key="item.documentId">
        <div class="document-name">
          <FileText :size="18" aria-hidden="true" />
          <div><strong>{{ item.originalName }}</strong><span class="badge" :data-state="item.shareEnabled ? 'COMPLETE' : ''">{{ visibility(item) }}</span></div>
        </div>
        <div class="document-controls">
          <button class="button" type="button" :disabled="busy" :aria-label="item.originalName + ' 다운로드'"
            @click="download(item)">다운로드</button>
          <button v-if="workspace && item.owned && (item.shareEnabled || !uploadDisabled)"
            :aria-describedby="item.shareEnabled ? revokeNoticeId : undefined"
            class="button" type="button" :disabled="busy" @click="share(item, !item.shareEnabled)">
            {{ item.shareEnabled ? '공유 해제' : '상대에게 공유' }}
          </button>
          <button v-if="workspace && item.owned && item.shareEnabled && item.ownerAiAllowed && !uploadDisabled"
            class="button" type="button" :disabled="busy" @click="share(item, true, !item.aiAllowed)">
            {{ item.aiAllowed ? '이 파일의 AI 사용 중지' : '이 파일의 AI 사용 허용' }}
          </button>
        </div>
      </li>
    </ul>
    <div class="document-actions">
      <button class="button" type="button" :disabled="busy" @click="run(load)">목록 새로고침</button>
      <button v-if="cursor" class="button" type="button" :disabled="busy" @click="run(() => load(true))">더 보기</button>
    </div>
  </component>
</template>

<style scoped>
.document-panel { border: 1px solid var(--border); border-radius: 8px; margin-block: 1rem; padding: .75rem 1rem; }
summary { cursor: pointer; font-weight: 600; }
.document-upload, .document-actions, .document-controls { display: flex; flex-wrap: wrap; gap: .5rem; align-items: center; }
.document-upload, .document-actions { margin-top: .75rem; }
li { display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: .75rem; border-top: 1px solid var(--border); padding: .75rem 0; }
.document-name { display: flex; align-items: flex-start; gap: .5rem; min-width: 0; overflow-wrap: anywhere; }
.document-name svg { flex: none; }
label { display: grid; gap: .25rem; }
.document-checkbox { display: flex; align-items: center; }
ul { padding: 0; list-style: none; }
small { display: block; color: var(--muted); }
dialog.document-panel.modal { margin:auto; }
.document-panel .document-upload { display:grid; grid-template-columns:minmax(0,1fr) auto; align-items:center; padding:16px; background:var(--soft); border-radius:12px; gap:12px; }
.file-pick { grid-column:1/-1; min-width:0; display:flex; flex-wrap:wrap; gap:10px; align-items:center; }
.file-pick input[hidden] { display:none; }
.file-pick .file-name { flex:1; min-width:80px; overflow-wrap:anywhere; font-size:15px; }
.team-app .file-pick button { width:auto; margin:0; }
.team-app .document-upload .document-checkbox { justify-self:start; align-items:center; gap:8px; font-size:14px; }
.document-panel .document-name div,.upload-privacy { display:flex; align-items:center; flex-wrap:wrap; gap:6px 10px; min-width:0; }
.document-panel li { padding:16px 0; flex-wrap:wrap; gap:12px; }
@media(max-width:520px){ .document-panel .document-upload { grid-template-columns:minmax(0,1fr); } }
.document-upload .file-limit { grid-column:1/-1; display:flex; gap:6px 14px; flex-wrap:wrap; margin:0; font-size:15px; font-weight:650; }
.file-limit span { color:var(--muted); font-size:14px; font-weight:400; }
.upload-privacy { font-size:14px; font-weight:650; }
.upload-privacy small { color:var(--muted); font-weight:450; font-size:14px; }
</style>

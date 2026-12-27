<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { FileText } from 'lucide-vue-next'
import { downloadDocument, listDocuments, shareDocument, uploadDocument } from './document-api'
import type { AttachedDocument, DocumentScope } from './document-api'

const props = defineProps<{ scope: DocumentScope; targetId: string; uploadDisabled?: boolean; standalone?: boolean }>()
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

function selectFile(event: Event) {
  file.value = (event.target as HTMLInputElement).files?.[0]
  resetUploadKey()
}

function resetUploadKey() { idempotencyKey = file.value ? crypto.randomUUID() : '' }

async function run(action: () => Promise<void>) {
  if (busy.value) return
  busy.value = true
  error.value = ''
  status.value = ''
  try { await action() }
  catch (e) { error.value = e instanceof Error ? e.message : '첨부 파일을 처리하지 못했어요.' }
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
  if (selected.size > 10 * 1024 * 1024) {
    error.value = '파일은 최대 10MiB까지 첨부할 수 있어요.'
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
  await run(async () => {
    const updated = await shareDocument(item.documentId, props.targetId, shared, aiAllowed)
    documents.value = documents.value.map(row => row.documentId === item.documentId ? updated : row)
    if (item.shareEnabled === updated.shareEnabled) {
      status.value = updated.aiAllowed ? '이 프로젝트의 AI 사용을 허용했어요.' : '이 프로젝트의 AI 사용 허용을 해제했어요.'
    } else {
      status.value = updated.shareEnabled ? '프로젝트 상대에게 파일을 공유했어요.' : '파일 공유를 해제했어요.'
    }
  })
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
  <component :is="standalone ? 'section' : 'details'" class="document-panel" :class="{ panel: standalone }"
             @toggle="($event.target as HTMLDetailsElement).open && !loaded && run(load)">
    <h2 v-if="standalone">프로젝트 자료</h2>
    <summary v-else>{{ workspace ? '프로젝트 첨부 파일' : '의뢰 초안 첨부 파일' }}</summary>
    <p v-if="standalone && !uploadDisabled" class="muted">첨부한 파일은 먼저 나에게만 보여요. 상대에게 전달하려면 파일에서 ‘상대에게 공유’를 누르세요.</p>
    <form v-if="!uploadDisabled" class="document-upload" @submit.prevent="add">
      <label>PDF 또는 UTF-8 TXT, 최대 10MiB
        <input ref="picker" type="file" accept=".pdf,.txt" :disabled="busy" @change="selectFile">
      </label>
      <label class="document-checkbox">
        <input v-model="ownerAiAllowed" type="checkbox" :disabled="busy" @change="resetUploadKey">
        파일의 AI 사용 허용
      </label>
      <button class="button" type="submit" :disabled="busy || !file">첨부하기</button>
    </form>
    <p v-if="error" role="alert">{{ error }}</p>
    <p v-if="status" role="status">{{ status }}</p>
    <p v-if="busy && !loaded" class="muted" role="status">첨부 파일을 불러오는 중이에요.</p>
    <p v-if="loaded && !documents.length" class="muted">볼 수 있는 첨부 파일이 없어요.</p>
    <ul v-if="documents.length">
      <li v-for="item in documents" :key="item.documentId">
        <div class="document-name">
          <FileText :size="18" aria-hidden="true" />
          <div><strong>{{ item.originalName }}</strong><small>{{ visibility(item) }}</small></div>
        </div>
        <div class="document-controls">
          <button class="button" type="button" :disabled="busy" :aria-label="item.originalName + ' 다운로드'"
            @click="download(item)">다운로드</button>
          <button v-if="workspace && item.owned && (item.shareEnabled || !uploadDisabled)"
            class="button" type="button" :disabled="busy" @click="share(item, !item.shareEnabled)">
            {{ item.shareEnabled ? '공유 해제' : '상대에게 공유' }}
          </button>
          <button v-if="workspace && item.owned && item.shareEnabled && item.ownerAiAllowed && !uploadDisabled"
            class="button" type="button" :disabled="busy" @click="share(item, true, !item.aiAllowed)">
            {{ item.aiAllowed ? '프로젝트 AI 허용 해제' : '프로젝트 AI 사용 허용' }}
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
</style>

<script setup lang="ts">
import { computed, onBeforeUnmount, ref } from 'vue'
import { downloadDocument, listDocuments, shareDocument, uploadDocument } from './document-api'
import type { AttachedDocument, DocumentScope } from './document-api'

const props = defineProps<{ scope: DocumentScope; targetId: string; uploadDisabled?: boolean }>()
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
onBeforeUnmount(() => { active = false })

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
  <details class="document-panel" @toggle="($event.target as HTMLDetailsElement).open && !loaded && run(load)">
    <summary>{{ workspace ? '프로젝트 첨부 파일' : '의뢰 초안 첨부 파일' }}</summary>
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
    <p v-if="loaded && !documents.length">볼 수 있는 첨부 파일이 없어요.</p>
    <ul v-if="documents.length">
      <li v-for="item in documents" :key="item.documentId">
        <span>{{ item.originalName }} <small>{{ item.shareEnabled ? '공유 중' : '나만 보기' }}</small></span>
        <button class="button" type="button" :disabled="busy" @click="download(item)">다운로드</button>
        <button v-if="workspace && item.owned && (item.shareEnabled || !uploadDisabled)"
          class="button" type="button" :disabled="busy" @click="share(item, !item.shareEnabled)">
          {{ item.shareEnabled ? '공유 해제' : '상대에게 공유' }}
        </button>
        <button v-if="workspace && item.owned && item.shareEnabled && item.ownerAiAllowed && !uploadDisabled"
          class="button" type="button" :disabled="busy" @click="share(item, true, !item.aiAllowed)">
          {{ item.aiAllowed ? '프로젝트 AI 허용 해제' : '프로젝트 AI 사용 허용' }}
        </button>
      </li>
    </ul>
    <div class="document-actions">
      <button class="button" type="button" :disabled="busy" @click="run(load)">목록 새로고침</button>
      <button v-if="cursor" class="button" type="button" :disabled="busy" @click="run(() => load(true))">더 보기</button>
    </div>
  </details>
</template>

<style scoped>
.document-panel { border: 1px solid var(--border); border-radius: 8px; margin-block: 1rem; padding: .75rem 1rem; }
summary { cursor: pointer; font-weight: 600; }
.document-upload, .document-actions, li { display: flex; flex-wrap: wrap; gap: .5rem; align-items: center; margin-top: .75rem; }
label { display: grid; gap: .25rem; }
.document-checkbox { display: flex; align-items: center; }
ul { padding: 0; }
span { overflow-wrap: anywhere; }
small { display: inline-block; opacity: .8; margin-inline-start: .25rem; }
</style>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { api, classifyWorkRequest, recordCorrection } from './change-api'
import type { ChangeRequest, CorrectionAction, ManualRequestKind, WorkRequestEvent } from './change-api'
import { errorMessage } from './policy-api'

const props = defineProps<{ request: ChangeRequest; writable: boolean; client: boolean }>()
const emit = defineEmits<{ updated: []; busy: [value: boolean] }>()
const kinds: Record<ManualRequestKind, string> = { UNKNOWN: '확인 필요', QUESTION: '질문', CORRECTION: '보완', CHANGE: '변경' }
const eventNames = { CLASSIFIED: '요청 유형 변경', SUBMIT_RESULT: '보완 결과 등록', CONFIRM: '의뢰인 확인', REQUEST_REWORK: '추가 보완 요청' }
const kind = ref(props.request.kind as ManualRequestKind)
const events = ref<WorkRequestEvent[]>([])
const cursor = ref<string | null>(null)
const note = ref('')
const evidenceUrl = ref('')
const busy = ref(false)
const error = ref('')
const discussion = computed(() => ['WAITING', 'DISCUSSING'].includes(props.request.status))
const submitting = computed(() => props.writable && !props.client && props.request.kind === 'CORRECTION' && discussion.value)
const responding = computed(() => props.writable && props.client && props.request.kind === 'CORRECTION' && props.request.status === 'AWAITING_CHECK')
let attempt: { signature: string; key: string } | undefined

async function load(more = false) {
  const query = more && cursor.value ? '?' + new URLSearchParams({ cursor: cursor.value }) : ''
  const page = await api<{ items: WorkRequestEvent[]; nextCursor: string | null }>(
    '/work-requests/' + props.request.workRequestId + '/events' + query)
  events.value = more ? [...events.value, ...page.items] : page.items
  cursor.value = page.nextCursor
}

async function run(task: () => Promise<void>) {
  if (busy.value) return
  busy.value = true
  emit('busy', true)
  error.value = ''
  try { await task() }
  catch (cause) { error.value = errorMessage(cause) }
  finally {
    busy.value = false
    emit('busy', false)
  }
}

function save() {
  const row = props.request
  if (!props.writable || !discussion.value || row.kind === kind.value) return
  return run(async () => {
    const signature = JSON.stringify([row.workRequestId, row.rowVersion, kind.value])
    if (attempt?.signature !== signature) attempt = { signature, key: crypto.randomUUID() }
    await classifyWorkRequest(row, kind.value, attempt.key)
    attempt = undefined
    emit('updated')
  })
}

function record(action: CorrectionAction) {
  if (action === 'SUBMIT_RESULT' ? !submitting.value : !responding.value) return
  if (action !== 'CONFIRM' && !note.value.trim()) return
  const row = props.request
  const detail = note.value.trim()
  const link = action === 'SUBMIT_RESULT' ? evidenceUrl.value.trim() : ''
  return run(async () => {
    const signature = JSON.stringify([row.workRequestId, row.rowVersion, action, detail, link])
    if (attempt?.signature !== signature) attempt = { signature, key: crypto.randomUUID() }
    await recordCorrection(row, action, detail, link, attempt.key)
    attempt = undefined
    note.value = evidenceUrl.value = ''
    emit('updated')
  })
}

onMounted(() => run(load))
</script>

<template>
  <section class="fields" aria-label="업무 요청 처리">
    <p>요청 유형 {{ kinds[request.kind as ManualRequestKind] ?? '확인 필요' }}</p>
    <p v-if="error" role="alert">{{ error }}</p>
    <form v-if="writable && discussion" class="fields" @submit.prevent="save">
      <p class="muted">기존 계약대로 작동하지 않으면 ‘보완’, 작업 범위를 바꾸려면 ‘변경’을 선택하세요.</p>
      <label>요청 유형<select v-model="kind" :disabled="busy">
        <option v-for="(label, value) in kinds" :key="value" :value="value">{{ label }}</option>
      </select></label>
      <button :disabled="busy || kind === request.kind">유형 저장</button>
    </form>
    <form v-if="submitting" class="fields" @submit.prevent="record('SUBMIT_RESULT')">
      <label>보완 결과<textarea v-model="note" rows="3" maxlength="2000" required :disabled="busy" /></label>
      <label>증빙 링크<input v-model="evidenceUrl" type="url" maxlength="1000" :disabled="busy" /></label>
      <button :disabled="busy || !note.trim()">보완 결과 등록</button>
    </form>
    <div v-if="responding" class="fields">
      <p class="muted">보완 결과가 맞으면 확인하고 완료하세요. 더 손볼 부분이 있다면 사유를 적어 추가 보완을 요청하세요.</p>
      <label>확인 내용 또는 추가 보완 사유<textarea v-model="note" rows="2" maxlength="2000" :disabled="busy" /></label>
      <div class="actions">
        <button type="button" :disabled="busy" @click="record('CONFIRM')">확인하고 완료</button>
        <button type="button" :disabled="busy || !note.trim()" @click="record('REQUEST_REWORK')">추가 보완 요청</button>
      </div>
    </div>
    <ol v-if="events.length" aria-label="요청 처리 이력">
      <li v-for="event in events" :key="event.id">
        <strong>{{ eventNames[event.type] }}</strong>
        <span v-if="event.detail.kind"> {{ kinds[event.detail.kind] }}</span>
        <p v-if="event.detail.note" class="preserve">{{ event.detail.note }}</p>
        <a v-if="event.detail.evidenceUrl && /^https?:\/\//i.test(event.detail.evidenceUrl)"
          :href="event.detail.evidenceUrl" target="_blank" rel="noopener noreferrer">증빙 열기</a>
      </li>
    </ol>
    <button v-if="cursor" type="button" :disabled="busy" @click="run(() => load(true))">이력 더 보기</button>
  </section>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { api, classifyWorkRequest, recordCorrection } from './change-api'
import type { ChangeRequest, CorrectionAction, ManualRequestKind, WorkRequestEvent } from './change-api'
import { errorMessage } from './policy-api'

const props = defineProps<{ request: ChangeRequest; writable: boolean; client: boolean }>()
const emit = defineEmits<{ updated: []; busy: [value: boolean] }>()
const kinds: Record<ManualRequestKind, string> = { UNKNOWN: '확인 필요', QUESTION: '질문', CORRECTION: '보완', CHANGE: '변경' }
const eventNames: Record<WorkRequestEvent['type'], string> = {
  CLASSIFIED: '요청 유형 변경', START_WORK: '개발자 보완 작업 시작', SUBMIT_RESULT: '개발자 보완 결과 등록',
  CONFIRM: '의뢰인 확인', REQUEST_REWORK: '의뢰인 추가 보완 요청',
}
const kind = ref(props.request.kind as ManualRequestKind)
const events = ref<WorkRequestEvent[]>([])
const cursor = ref<string | null>(null)
const note = ref('')
const evidenceUrl = ref('')
const busy = ref(false)
const error = ref('')
const discussion = computed(() => !props.request.originInspectionId && ['WAITING', 'DISCUSSING'].includes(props.request.status))
const correction = computed(() => props.writable && !props.request.originInspectionId && props.request.kind === 'CORRECTION')
const starting = computed(() => correction.value && !props.client && discussion.value)
const submitting = computed(() => correction.value && !props.client && (discussion.value || props.request.status === 'IN_PROGRESS'))
const responding = computed(() => correction.value && props.client && props.request.status === 'AWAITING_CHECK')
const hasDraft = computed(() => !!(note.value.trim() || evidenceUrl.value.trim()))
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
  if (action === 'START_WORK') {
    if (!starting.value || hasDraft.value) return
  } else if (action === 'SUBMIT_RESULT' ? !submitting.value : !responding.value) return
  if ((action === 'SUBMIT_RESULT' || action === 'REQUEST_REWORK') && !note.value.trim()) return
  const row = props.request
  const detail = note.value.trim()
  const link = action === 'SUBMIT_RESULT' ? evidenceUrl.value.trim() : ''
  return run(async () => {
    const signature = JSON.stringify([row.workRequestId, row.rowVersion, row.stateEpoch, action, detail, link])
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
  <section class="task-stage" aria-label="업무 요청 처리">
    <div class="workflow-bar">
      <h3>{{ submitting ? '보완 결과 제출' : responding ? '보완 결과 확인' : discussion ? '요청 분류' : '처리 이력' }}</h3>
      <span v-if="!discussion || !writable" class="badge">{{ kinds[request.kind as ManualRequestKind] ?? '분류 전' }}</span>
    </div>
    <p v-if="error" role="alert">{{ error }}</p>
    <form v-if="writable && discussion" class="fields classify" @submit.prevent="save">
      <label>요청 유형<select v-model="kind" :disabled="busy">
        <option v-for="(label, value) in kinds" :key="value" :value="value">{{ label }}</option>
      </select></label>
      <button :disabled="busy || kind === request.kind">유형 저장</button>
    </form>
    <div v-if="starting" class="fields">
      <p class="muted">작업을 시작하면 의뢰인에게 ‘보완 작업 중’으로 표시됩니다. 이미 작업을 마쳤다면 바로 결과를 등록하세요.</p>
      <button type="button" :disabled="busy || hasDraft" @click="record('START_WORK')">보완 작업 시작</button>
    </div>
    <p v-if="correction && request.status === 'IN_PROGRESS'" role="status">
      {{ client ? '개발자가 보완 작업 중입니다. 결과가 등록되면 직접 확인해 주세요.' : '보완 작업 중입니다. 작업을 마치면 결과를 등록해 주세요.' }}
    </p>
    <p v-if="correction && !client && request.status === 'AWAITING_CHECK'" role="status">
      의뢰인 확인 대기 중입니다. 의뢰인이 보완 결과를 확인해야 이 요청이 완료됩니다.
    </p>
    <form v-if="submitting" class="fields" @submit.prevent="record('SUBMIT_RESULT')">
      <label>보완 결과<textarea v-model="note" rows="3" maxlength="2000" required :disabled="busy" /></label>
      <label>증빙 링크<input v-model="evidenceUrl" type="url" maxlength="1000" :disabled="busy" /></label>
      <button class="primary" :disabled="busy || !note.trim()">보완 결과 등록</button>
    </form>
    <div v-if="responding" class="fields">
      <label>확인한 내용이나 더 고쳐야 하는 이유<textarea v-model="note" rows="2" maxlength="2000" :disabled="busy" /></label>
      <div class="actions">
        <button class="primary" type="button" :disabled="busy" @click="record('CONFIRM')">확인하고 완료</button>
        <button type="button" :disabled="busy || !note.trim()" @click="record('REQUEST_REWORK')">추가 보완 요청</button>
      </div>
    </div>
    <ol class="task-timeline" v-if="events.length" aria-label="요청 처리 이력">
      <li v-for="event in events" :key="event.id">
        <span class="badge">{{ eventNames[event.type] }}</span>
        <span v-if="event.detail.kind"> {{ kinds[event.detail.kind] }}</span>
        <time class="muted" :datetime="event.createdAt"> {{ new Date(event.createdAt).toLocaleString('ko-KR') }}</time>
        <p v-if="event.detail.note" class="preserve">{{ event.detail.note }}</p>
        <a v-if="event.detail.evidenceUrl && /^https?:\/\//i.test(event.detail.evidenceUrl)"
          :href="event.detail.evidenceUrl" target="_blank" rel="noopener noreferrer">증빙 열기</a>
      </li>
    </ol>
    <button v-if="cursor" type="button" :disabled="busy" @click="run(() => load(true))">이력 더 보기</button>
  </section>
</template>

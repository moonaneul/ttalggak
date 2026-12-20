<script setup lang="ts">
import { computed, inject, nextTick, onBeforeUnmount, onMounted, ref, shallowRef, useId, watch } from 'vue'
import { routeLocationKey } from 'vue-router'
import { canExtract, extractDocument, listDocuments } from './document-api'
import type { AttachedDocument, DocumentCandidate, DocumentRow, Extraction } from './document-api'
import { ApiError } from './session-api-client'

const props = defineProps<{ workspaceId: string; item: AttachedDocument; cursor: string | null }>()
const emit = defineEmits<{ close: [message?: string] }>()
const labels = { AMOUNT: '금액', PERIOD: '기간', INCLUDED: '포함', EXCLUDED: '제외', DISCUSS: '협의' }
const denied = '이 문서의 조건을 더 이상 볼 수 없어요. 목록을 새로고침하고 공유와 AI 사용 권한을 확인해 주세요.'
const result = shallowRef<Extraction>()
const candidateRows = computed(() => result.value?.rows.filter(row => row.candidates.length) ?? [])
const error = ref('')
const source = ref<HTMLDetailsElement>()
const selected = shallowRef<DocumentCandidate>()
const editing = shallowRef<DocumentCandidate>()
const draft = ref('')
const prefix = useId()
const controller = new AbortController()
const { signal } = controller
let timer: ReturnType<typeof setInterval> | undefined
let checking = false
let originButton: HTMLElement | undefined

function discard() {
  controller.abort()
  clearInterval(timer)
  result.value = selected.value = editing.value = undefined
  draft.value = ''
  originButton = undefined
}

function close(message?: string) {
  discard()
  emit('close', message)
}

// Only refresh the grant metadata. Never repeat the extraction in the background.
async function checkGrant() {
  if (checking || signal.aborted) return
  checking = true
  try {
    const page = await listDocuments('workspace', props.workspaceId, props.cursor, signal)
    const current = page.items.find(item => item.documentId === props.item.documentId)
    if (!signal.aborted && (!current || !canExtract(current) || current.sha256 !== props.item.sha256)) close(denied)
  } catch {
    if (!signal.aborted) close('권한을 다시 확인할 수 없어 조건을 닫았어요. 연결 상태를 확인하고 목록을 새로고침해 주세요.')
  } finally { checking = false }
}

async function load() {
  if (!canExtract(props.item)) return close(denied)
  try {
    const data = await extractDocument(props.workspaceId, props.item.documentId, signal)
    if (signal.aborted) return
    if (!canExtract(props.item) || data.documentId !== props.item.documentId || data.sha256 !== props.item.sha256) return close(denied)
    if (!data.rows.every(row => row.candidates.every(c => c.quote && row.cells[c.cell - 1]?.includes(c.quote)))) {
      error.value = '후보의 출처를 확인할 수 없어요. 원본 파일을 내려받아 확인해 주세요.'
      return
    }
    result.value = data
    timer = setInterval(checkGrant, 4000)
  } catch (cause) {
    if (signal.aborted) return
    const status = cause instanceof ApiError ? cause.status : 0
    if (status === 401) return close('로그인 상태를 확인한 뒤 다시 시도해 주세요.')
    if (status === 403 || status === 404) return close(denied)
    if (status === 413) error.value = '조건을 추출할 수 있는 분량을 넘었어요. 문서를 2MiB, 30쪽, 8만 자 이내로 더 작게 나눠서 다시 첨부해 주세요.'
    else if (status === 422) error.value = '문자를 읽을 수 없어요. 글자를 선택할 수 있는 PDF나 UTF-8 TXT로 다시 첨부해 주세요.'
    else if (status === 503) error.value = '지금은 문서를 처리할 수 없어요. 잠시 후 후보를 닫고 다시 열어 주세요.'
    else error.value = '조건을 불러오지 못했어요. 연결 상태를 확인하고 후보를 닫았다가 다시 열어 주세요.'
  }
}

function leave() { close() }
function hide() { if (document.hidden) leave() }
const route = inject(routeLocationKey, null)
if (route) watch(() => route.fullPath, leave)
onMounted(() => {
  window.addEventListener('pagehide', leave)
  document.addEventListener('visibilitychange', hide)
  void load()
})
onBeforeUnmount(() => {
  discard()
  window.removeEventListener('pagehide', leave)
  document.removeEventListener('visibilitychange', hide)
})

function edit(candidate?: DocumentCandidate) {
  editing.value = candidate
  draft.value = candidate?.value ?? ''
}
function lineId(row: DocumentRow) { return prefix + '-' + row.page + '-' + row.line }
async function reveal(event: Event, row: DocumentRow, candidate: DocumentCandidate) {
  if (!source.value) return
  originButton = event.currentTarget as HTMLElement
  selected.value = candidate
  source.value.open = true
  await nextTick()
  const target = document.getElementById(lineId(row))
  target?.focus({ preventScroll: true })
  target?.scrollIntoView({ block: 'center' })
}
</script>

<template>
  <section class="extraction" aria-label="문서 조건 후보">
    <h3>문서 조건 후보 · 미확정</h3>
    <p class="muted">문서에서 규칙으로 찾은 내용이에요. 원문과 대조해 주세요. 열람이나 임시 수정으로 원본과 계약이 바뀌거나 합의가 성립하지 않아요.</p>
    <p v-if="error" class="error" role="alert">{{ error }}</p>
    <p v-else-if="!result" role="status">문서에서 조건을 찾고 있어요.</p>
    <template v-else>
      <p v-for="kind in result.conflicts" :key="kind" class="conflict">
        <strong>{{ labels[kind] }} 충돌</strong> · 서로 다른 값이 있어요. 각 값이 나온 위치를 비교해 주세요.
      </p>
      <p v-for="kind in result.undecided" :key="kind" class="muted">
        <strong>{{ labels[kind] }} 미정</strong> · {{ kind === 'PERIOD' ? '납기일이나 작업 기간을' : '작업 비용을' }} 상대와 확인해 주세요.
      </p>
      <p v-if="!candidateRows.length">조건을 찾지 못했어요. 원문을 직접 확인해 주세요.</p>
      <article v-for="row in candidateRows" :key="lineId(row)" class="condition-group">
        <h4>{{ row.page }}쪽 {{ row.line }}행</h4>
        <div v-for="(candidate, i) in row.candidates" :key="i" class="condition">
          <div class="condition-value">
            <strong>{{ labels[candidate.kind] }}</strong> {{ candidate.value }}
            <p class="muted">{{ candidate.cell }}열 · “{{ candidate.quote }}”</p>
          </div>
          <button class="button" type="button" :aria-controls="lineId(row)" @click="reveal($event, row, candidate)">원문 보기</button>
          <button class="button" type="button" v-if="editing !== candidate" :disabled="!!editing" @click="edit(candidate)">후보 수정</button>
          <div v-if="editing === candidate" class="draft">
            <label>{{ labels[candidate.kind] }} 후보 임시 수정
              <input v-model="draft" maxlength="2000" autocomplete="off" @keydown.esc="edit()" @keydown.enter.prevent>
            </label>
            <p>수정한 문구는 이 화면에서만 검토할 수 있어요. 저장되거나 상대에게 공유되지 않아요.</p>
            <button class="button" type="button" @click="edit()">수정 취소</button>
          </div>
        </div>
      </article>
      <details ref="source" class="source">
        <summary>문서 원문 보기 · {{ result.originalName }}</summary>
        <p class="muted">글자를 추출한 순서로 표시했어요. 원래 배치와 표는 ‘다운로드’로 확인해 주세요.</p>
        <div class="source-lines">
          <div v-for="row in result.rows" :key="lineId(row)" :id="lineId(row)" tabindex="-1" class="source-line"
               :class="{ selected: selected && row.candidates.includes(selected) }">
            <strong>{{ row.page }}쪽 {{ row.line }}행</strong>
            <p>{{ row.text }}</p>
            <template v-if="selected && row.candidates.includes(selected)">
              <p>{{ selected.cell }}열 · <mark>{{ row.cells[selected.cell - 1] }}</mark></p>
              <button class="button" type="button" @click="originButton?.focus()">후보로 돌아가기</button>
            </template>
          </div>
        </div>
      </details>
    </template>
  </section>
</template>

<style scoped>
.extraction { flex: 1 1 100%; min-width: 0; display: grid; gap: 12px; background: var(--soft); padding: 14px; border-radius: 10px; line-height: 1.55; }
.extraction :is(h3, h4, p) { margin: 0; }
.conflict, .condition-group, .source { padding: 12px; border-radius: 8px; background: var(--paper); }
.conflict, .source mark { color: var(--yellow-text); background: var(--yellow-soft); }
.condition { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; border-top: 1px solid var(--border); margin-top: 8px; padding-top: 8px; }
.condition-value { flex: 1 1 210px; min-width: 0; }
.condition-value strong { color: var(--primary-hover); margin-right: 6px; }
.draft { flex: 1 1 100%; min-width: 0; display: grid; justify-items: start; gap: 8px; }
.draft label, .draft input { width: 100%; min-width: 0; }
.source summary { cursor: pointer; font-weight: 650; }
.source-lines { max-height: 45vh; overflow-y: auto; margin-top: 10px; }
.source-line { padding: 10px; border-bottom: 1px solid var(--border); }
.source-line p { white-space: pre-wrap; }
.source-line.selected { background: var(--selected); outline: 2px solid var(--primary); outline-offset: -2px; }
@media (max-width: 640px) {
  .extraction, .condition-group, .source { padding: 10px; }
  .condition-value { flex-basis: 100%; }
}
</style>

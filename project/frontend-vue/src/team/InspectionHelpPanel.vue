<script setup lang="ts">
import { computed, nextTick, onMounted, ref } from 'vue'
import { ApiError, getInspection, readInspectionHelp, replyInspectionHelp, requestInspectionHelp } from './change-api'
import type { Inspection, InspectionHelp } from './change-api'

const props = defineProps<{ row: Inspection; client: boolean; archived: boolean; disabled: boolean; initialHelp?: string }>()
const emit = defineEmits<{ updated: [row: Inspection, message: string, helpId: string]; busy: [value: boolean]; refresh: [] }>()
const ids = computed(() => [...(props.row.helpRequestIds ?? [])].reverse())
const panel = ref<HTMLElement>()
const selected = ref(props.initialHelp ? ids.value.find(id => id === props.initialHelp) ?? '' : ids.value[0] ?? '')
const missingHelp = ref(Boolean(props.initialHelp && !selected.value))
const help = ref<InspectionHelp | null>(null)
const drafts = new Map<string, { instructions: string; evidence: string }>()
const chosen = ref<string[]>([])
const instructions = ref('')
const evidence = ref('')
const loading = ref(false)
const saving = ref(false)
const stale = ref(false)
const error = ref('')
let attempt: { signature: string; key: string } | undefined
const current = computed(() => props.row.basisCurrent && props.row.status === 'OPEN' && !props.archived)
const writable = computed(() => current.value && !stale.value)
const locked = computed(() => props.disabled || loading.value || saving.value)
const eligible = computed(() => props.row.criteria.filter(item =>
  ['BLOCKED', 'EVIDENCE_PENDING'].includes(item.result) &&
  !(help.value?.basisCurrent && help.value.criterionIds.includes(item.criterionId))))
const canReply = computed(() => writable.value && !props.client && help.value?.basisCurrent && help.value.status !== 'CLOSED')
const date = new Intl.DateTimeFormat('ko-KR', { dateStyle: 'medium', timeStyle: 'short', timeZone: 'Asia/Seoul' })

async function load(more = false) {
  if (!selected.value || loading.value) return
  loading.value = true
  missingHelp.value = false
  error.value = ''
  const previous = more ? help.value : null
  if (!more) {
    if (help.value && !props.client) {
      drafts.set(help.value.helpRequestId, { instructions: instructions.value, evidence: evidence.value })
    }
    help.value = null
    chosen.value = []
    instructions.value = drafts.get(selected.value)?.instructions ?? ''
    evidence.value = drafts.get(selected.value)?.evidence ?? ''
  }
  try {
    const page = await readInspectionHelp(selected.value, previous?.nextCursor)
    if (page.helpRequestId !== selected.value || page.inspectionId !== props.row.inspectionId ||
        page.deliveryId !== props.row.deliveryId || (previous && page.rowVersion !== previous.rowVersion)) {
      stale.value = true
      return
    }
    if (page.inspectionVersion !== props.row.rowVersion || page.stateEpoch !== props.row.stateEpoch) stale.value = true
    help.value = previous ? { ...page, responses: [...previous.responses, ...page.responses] } : page
  } catch {
    error.value = '도움 요청을 불러오지 못했어요. 다시 시도해 주세요.'
  } finally { loading.value = false }
}
onMounted(async () => {
  await load()
  if (props.initialHelp) {
    await nextTick()
    panel.value?.focus()
  }
})

async function send() {
  if (locked.value || !writable.value) return
  const row = props.row
  const target = help.value
  const text = instructions.value.trim()
  const proof = evidence.value.trim()
  const criteria = eligible.value.filter(item => chosen.value.includes(item.criterionId)).map(item => item.criterionId)
  if (props.client ? !criteria.length : !target || !canReply.value || !text || !proof) return
  const signature = JSON.stringify([row.inspectionId, row.rowVersion, row.stateEpoch,
    props.client ? criteria : [target?.helpRequestId, target?.rowVersion, text, proof]])
  if (signature !== attempt?.signature) attempt = { signature, key: crypto.randomUUID() }
  saving.value = true
  emit('busy', true)
  error.value = ''
  let saved = false
  try {
    const savedHelp = !props.client && target
      ? await replyInspectionHelp(target, text, proof, attempt.key)
      : await requestInspectionHelp(row, criteria, attempt.key)
    saved = true
    const updated = await getInspection(row.inspectionId)
    if (updated.inspectionId !== row.inspectionId || updated.deliveryId !== row.deliveryId) throw new Error()
    emit('updated', updated, props.client ? '개발자에게 확인 방법과 증빙을 요청했어요.' : '답변을 보냈어요. 의뢰인이 직접 다시 확인합니다.', savedHelp.helpRequestId)
  } catch (cause) {
    const code = cause instanceof ApiError ? cause.code : ''
    stale.value = saved || ['STALE_REVISION', 'STATE_CONFLICT', 'IDEMPOTENCY_EXPIRED'].includes(code)
    error.value = saved ? '저장했지만 최신 검수 내용을 불러오지 못했어요.'
      : code === 'STATE_CONFLICT' ? '이미 요청한 항목이 있거나 검수 상태가 바뀌었어요.'
      : stale.value ? '검수 내용이 변경되어 전송하지 못했어요.' : '전송 결과를 확인하지 못했어요. 다시 시도해 주세요.'
  } finally {
    saving.value = false
    emit('busy', false)
  }
}
</script>

<template>
  <section v-if="ids.length || stale || missingHelp || (current && (!client || eligible.length))"
           ref="panel" class="help" aria-label="검수 도움" tabindex="-1">
    <h4>검수 도움</h4>
    <p v-if="error" role="alert">{{ error }}</p>
    <p v-if="missingHelp" role="alert">이 검수 기록에서 해당 도움 요청을 찾을 수 없어요.</p>
    <p v-if="loading" role="status">도움 요청을 확인하고 있어요.</p>
    <button type="button" :disabled="locked" @click="emit('refresh')">최신 검수와 답변 불러오기</button>
    <p v-if="!client && !ids.length">현재 받은 도움 요청이 없어요.</p>
    <label v-if="ids.length">도움 요청 내역
      <select v-model="selected" :disabled="locked" @change="load()">
        <option v-if="!selected" value="" disabled>도움 요청 선택</option>
        <option v-for="(id,index) in ids" :key="id" :value="id">요청 {{ ids.length - index }}{{ index === 0 ? ' (최근)' : '' }}</option>
      </select>
    </label>
    <button v-if="selected && !help && !loading && !stale" type="button" :disabled="locked" @click="load()">다시 시도</button>
    <p v-if="stale">최신 검수 내용을 불러온 뒤 확인해 주세요.</p>
    <template v-if="help">
      <strong>{{ !help.basisCurrent ? '이전 요청' : help.status === 'CLOSED' ? '종료된 요청' : help.status === 'OPEN' ? '개발자 답변 대기' : '답변 도착' }}</strong>
      <ul>
        <li v-for="item in row.criteria.filter(c => help?.criterionIds.includes(c.criterionId))" :key="item.criterionId">
          {{ item.title }} — {{ item.method }}
          <p v-if="help.basisCurrent">{{ item.actualResult }}</p>
        </li>
      </ul>
      <article v-for="reply in help.responses" :key="reply.responseId">
        <strong>개발자 답변</strong>
        <time :datetime="reply.createdAt">{{ date.format(new Date(reply.createdAt)) }} (한국 시간)</time>
        <p>{{ reply.instructions }}</p>
        <strong>증빙 설명</strong>
        <p>{{ reply.evidenceText }}</p>
      </article>
      <button v-if="help.nextCursor" type="button" :disabled="locked || stale" @click="load(true)">답변 더 보기</button>
      <p v-if="client && writable && help.basisCurrent && help.status !== 'CLOSED' && help.responses.length">직접 다시 확인한 뒤 위 항목의 ‘결과 기록’에서 저장해 주세요. 답변만으로는 검수가 완료되지 않아요.</p>
      <form v-if="canReply" @submit.prevent="send">
        <label>따라 할 방법<textarea v-model="instructions" required maxlength="2000" rows="3" :disabled="locked" /></label>
        <label>증빙 설명<textarea v-model="evidence" required maxlength="2000" rows="3" :disabled="locked" /></label>
        <button :disabled="locked || !instructions.trim() || !evidence.trim()">답변 보내기</button>
      </form>
    </template>
    <form v-if="client && writable && eligible.length && (!ids.length || help)" @submit.prevent="send">
      <fieldset :disabled="locked">
        <legend>확인 방법이나 증빙이 필요한 항목</legend>
        <label v-for="item in eligible" :key="item.criterionId" class="choice">
          <input v-model="chosen" type="checkbox" :value="item.criterionId">
          {{ item.title }} — {{ item.actualResult }}
        </label>
      </fieldset>
      <p>확인 방법을 묻는 요청이에요. 수정 요청과는 별도로 기록됩니다.</p>
      <button :disabled="locked || !chosen.length">개발자에게 도움 요청</button>
    </form>
  </section>
</template>

<style scoped>
.help, form, article, label { display: grid; gap: .6rem; min-width: 0; }
.help { padding: 1rem; background: var(--canvas); border-radius: .75rem; overflow-wrap: anywhere; }
article { border-left: 3px solid var(--blue); padding-left: 1rem; }
fieldset { min-width: 0; border: 1px solid var(--border); border-radius: .5rem; }
.choice { display: flex; align-items: center; margin: .5rem 0; }
.choice input { width: auto; }
textarea, select { width: 100%; padding: .55rem; font: inherit; }
h4, p, ul { margin: 0; }
p { white-space: pre-wrap; }
</style>

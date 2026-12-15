<script setup lang="ts">
import { computed, nextTick, onMounted, ref } from 'vue'
import GalleryCard from '../GalleryCard.vue'
import { ownPostings, postingDetail, cancelPosting, deletePosting, revisePosting, errorMessage, postingState, type Posting, type Summary } from '../policy-api'
import { useAuthStore } from '../auth-store'
import { canStartTrade } from '../access'

const auth = useAuthStore()
const canWrite = computed(() => canStartTrade(auth.member))
const rows = ref<Summary[]>([]), cursor = ref<string | null>(null), busy = ref(false), error = ref(''), notice = ref('')
const dialog = ref<HTMLDialogElement>(), selected = ref<Posting | null>(null), action = ref<'edit' | 'delete' | 'cancel'>('edit'), confirmed = ref(false)
const title = ref(''), brief = ref(''), budget = ref('NEGOTIABLE'), amount = ref<number | null>(null), deadline = ref('NEGOTIABLE'), date = ref('')
let attempt: { body: string; key: string } | null = null
let returnFocus: HTMLElement | null = null
const editable = (state: string) => ['OPEN', 'PAUSED', 'EXPIRED'].includes(state)
async function load(more = false) { if (busy.value) return; busy.value = true; error.value = ''; try { const page = await ownPostings(more ? cursor.value ?? undefined : undefined); rows.value = more ? [...rows.value, ...page.items] : page.items; cursor.value = page.nextCursor } catch (e) { error.value = errorMessage(e) } finally { busy.value = false } }
function fields(p: Posting) { title.value = p.title; brief.value = p.brief; budget.value = p.budgetMode; amount.value = p.budgetAmountWon; deadline.value = p.deadlineMode; date.value = p.desiredCompletionDate ?? '' }
async function open(row: Summary, mode: 'edit' | 'delete' | 'cancel', trigger: EventTarget | null) {
  if (busy.value) return
  busy.value = true; error.value = ''; notice.value = ''
  try {
    selected.value = await postingDetail(row.postingId)
    action.value = mode; confirmed.value = false; attempt = null
    fields(selected.value)
  } catch (e) {
    error.value = errorMessage(e)
    return
  } finally { busy.value = false }
  await nextTick()
  returnFocus = trigger instanceof HTMLElement ? trigger : null
  dialog.value?.showModal()
}
async function closed() {
  if (dialog.value?.open) return
  selected.value = null
  const trigger = returnFocus
  returnFocus = null
  await nextTick()
  if (trigger?.isConnected) trigger.focus()
}
async function reloadSelected() { if (!selected.value || busy.value) return; busy.value = true; try { selected.value = await postingDetail(selected.value.postingId); fields(selected.value); attempt = null; error.value = ''; notice.value = '최신 내용을 불러왔습니다. 다시 확인해 주세요.' } catch (e) { error.value = errorMessage(e) } finally { busy.value = false } }
async function submit() {
  if (!canWrite.value || !selected.value || busy.value || action.value !== 'edit' && !confirmed.value) return
  const values = { title: title.value.trim(), brief: brief.value.trim(), budgetMode: budget.value, budgetAmountWon: budget.value === 'AMOUNT' ? amount.value : null, deadlineMode: deadline.value, desiredCompletionDate: deadline.value === 'DATE' ? date.value : null }
  const body = JSON.stringify([action.value, selected.value.postingRevisionId, selected.value.rowVersion, values])
  if (attempt?.body !== body) attempt = { body, key: crypto.randomUUID() }
  busy.value = true; error.value = ''
  try {
    if (action.value === 'delete') { const result = await deletePosting(selected.value, attempt.key); notice.value = result.outcome === 'DELETED' ? '공고를 삭제했습니다.' : '모집을 취소하고 기존 지원 이력을 보존했습니다.' }
    else if (action.value === 'cancel') { await cancelPosting(selected.value, attempt.key); notice.value = '모집을 취소했습니다. 공고 이력은 내 공고에서 확인할 수 있습니다.' }
    else { await revisePosting(selected.value, values, attempt.key); notice.value = '변경 사항을 저장했습니다. 핵심 조건이 바뀌면 기존 지원자에게 알림을 보냅니다.' }
    dialog.value?.close(); selected.value = null
  } catch (e) { error.value = errorMessage(e) }
  finally { busy.value = false }
  if (!selected.value) await load()
}
onMounted(() => load())
</script>
<template>
  <header class="page-head">
    <div><h1>내 공고</h1><p class="muted">공고별로 개발자 경험을 살펴보고 제출된 제안을 비교하세요.</p></div>
    <div class="actions"><button :disabled="busy" @click="load()">새로고침</button><RouterLink v-if="canWrite" :to="{ name: 'intake' }" class="primary button-link">새 공고 작성</RouterLink></div>
  </header>
  <p v-if="notice" role="status" class="message">{{ notice }}</p><p v-if="error && !selected" role="alert" class="error">{{ error }}</p><p v-if="busy && !selected" role="status">공고를 불러오는 중…</p>
  <p v-if="!busy && !error && !rows.length" class="panel empty">등록한 공고가 없어요.</p>
  <div v-if="rows.length" class="gallery-grid">
    <GalleryCard v-for="row in rows" :key="row.postingId" kind="posting" heading="h2"
      :title="row.title" :badge="postingState(row.status)">
      <p class="gallery-meta">
        <span>{{ row.budgetAmountWon == null ? '예산 협의' : row.budgetAmountWon.toLocaleString('ko-KR') + '원' }}</span>
        <span>{{ row.desiredCompletionDate ? '완료 희망 ' + row.desiredCompletionDate : '일정 협의' }}</span>
      </p>
      <template #actions>
        <RouterLink :to="{ name: 'posting-detail', params: { id: row.postingId }, query: { from: 'postings' } }" class="button-link">공고 보기</RouterLink>
        <RouterLink :to="{ name: 'posting-applicants', params: { id: row.postingId } }" class="button-link">지원자 확인</RouterLink>
        <RouterLink v-if="row.status === 'OPEN'" :to="{ name: 'posting-recommendations', params: { id: row.postingId } }" class="button-link primary">AI 개발자 추천</RouterLink>
        <template v-if="canWrite && editable(row.status)">
          <button :disabled="busy" @click="open(row, 'edit', $event.currentTarget)">수정</button>
          <button v-if="row.status === 'OPEN'" :disabled="busy" @click="open(row, 'cancel', $event.currentTarget)">모집 취소</button>
          <button class="danger-outline" :disabled="busy" @click="open(row, 'delete', $event.currentTarget)">삭제 또는 취소</button>
        </template>
      </template>
    </GalleryCard>
  </div>
  <button v-if="cursor" class="postings-more" :disabled="busy" @click="load(true)">공고 더 보기</button>
  <dialog ref="dialog" class="modal" aria-labelledby="posting-modal-title" @cancel="busy && $event.preventDefault()" @close="closed">
    <template v-if="selected"><div class="page-head"><h2 id="posting-modal-title">{{ { edit: '공고 수정', delete: '공고 삭제 또는 모집 취소', cancel: '모집 취소' }[action] }}</h2><button type="button" autofocus :disabled="busy" aria-label="닫기" @click="dialog?.close()">닫기</button></div><p v-if="error" role="alert" class="error">{{ error }}</p><button v-if="error" type="button" :disabled="busy" @click="reloadSelected">최신 내용 다시 불러오기</button>
      <form class="fields" @submit.prevent="submit"><template v-if="action === 'edit'"><label>공고 제목<input v-model="title" maxlength="160" required></label><label>설명<textarea v-model="brief" rows="4" maxlength="4000" required></textarea></label><div class="form-grid"><label>예산<select v-model="budget" aria-label="예산"><option value="NEGOTIABLE">협의</option><option value="AMOUNT">금액 입력</option></select></label><label v-if="budget === 'AMOUNT'">예산 금액(원)<input v-model.number="amount" type="number" min="1" max="999999999999999" step="1" required></label><label>희망 완료일<select v-model="deadline" aria-label="희망 완료일"><option value="NEGOTIABLE">협의</option><option value="DATE">날짜 입력</option></select></label><label v-if="deadline === 'DATE'">완료 희망 날짜<input v-model="date" type="date" required></label></div><p class="muted">핵심 조건이 바뀌면 기존 지원자에게 변경 알림이 전달됩니다.</p></template>
        <template v-else><p><strong>{{ selected.title }}</strong></p><p v-if="action === 'cancel'">새 지원을 닫고 공고 이력은 내 공고에 보관합니다.</p><p v-else>지원 이력이 없으면 목록에서 삭제됩니다. 지원 이력이 있으면 모집이 취소되고 기존 이력은 유지됩니다.</p><label class="check"><input v-model="confirmed" type="checkbox" required>처리 내용을 확인했습니다.</label></template><button :class="action !== 'edit' ? 'danger' : 'primary'" :disabled="busy || action !== 'edit' && !confirmed">{{ busy ? '처리 중…' : action !== 'edit' ? '확인하고 처리하기' : '변경 사항 저장' }}</button></form>
    </template>
  </dialog>
</template>

<style scoped>
.postings-more { margin-top: 16px; }
.modal p { word-break: keep-all; overflow-wrap: anywhere; }
</style>

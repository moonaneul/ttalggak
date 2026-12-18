<script setup lang="ts">
import RequestText from '../RequestText.vue'
import { computed, nextTick, onMounted, ref } from 'vue'
import { ArrowRight, Plus } from 'lucide-vue-next'
import CompletionDate from '../CompletionDate.vue'
import GalleryCard from '../GalleryCard.vue'
import { ownPostings, postingDetail, cancelPosting, deletePosting, revisePosting, reopenPosting, errorMessage, postingState, type Posting, type PostingItem, type Summary } from '../policy-api'
import { useAuthStore } from '../auth-store'
import { canStartTrade } from '../access'

const auth = useAuthStore()
const canWrite = computed(() => canStartTrade(auth.member))
const rows = ref<Summary[]>([]), cursor = ref<string | null>(null), busy = ref(false), error = ref(''), notice = ref('')
type PostingAction = 'edit' | 'delete' | 'reopen' | 'cancel'
const dialog = ref<HTMLDialogElement>(), selected = ref<Posting | null>(null), action = ref<PostingAction>('edit'), confirmed = ref(false)
const title = ref(''), brief = ref(''), budget = ref<Posting['budgetMode']>('NEGOTIABLE'), amount = ref<number | null>(null), deadline = ref<Posting['deadlineMode']>('NEGOTIABLE'), date = ref('')
const items = ref<Omit<PostingItem, 'itemId'>[]>([])
const newRecruitDeadline = ref('')
const actionTitles = { edit: '공고 수정', cancel: '모집 취소', delete: '공고 삭제 또는 모집 취소', reopen: '공고 재모집' }
const submitLabels = { edit: '변경 사항 저장', cancel: '확인하고 처리하기', delete: '확인하고 처리하기', reopen: '재모집 시작' }
const formatDeadline = new Intl.DateTimeFormat('ko-KR', { dateStyle: 'medium', timeStyle: 'short', timeZone: 'Asia/Seoul' })
let attempt: { body: string; key: string } | null = null
let returnFocus: HTMLElement | null = null
const editable = (state: string) => ['OPEN', 'PAUSED', 'EXPIRED'].includes(state)
const canReopen = (state: string) => ['EXPIRED', 'PAUSED', 'CANCELED'].includes(state)
async function load(more = false) { if (busy.value) return; busy.value = true; error.value = ''; try { const page = await ownPostings(more ? cursor.value ?? undefined : undefined); rows.value = more ? [...rows.value, ...page.items] : page.items; cursor.value = page.nextCursor } catch (e) { error.value = errorMessage(e) } finally { busy.value = false } }
function fields(p: Posting) { title.value = p.title; brief.value = p.brief; budget.value = p.budgetMode; amount.value = p.budgetAmountWon; deadline.value = p.deadlineMode; date.value = p.desiredCompletionDate ?? ''; items.value = p.items.map(({ itemId: omitted, ...item }) => item) }
async function open(row: Summary, mode: PostingAction, trigger: EventTarget | null) {
  if (busy.value) return
  busy.value = true
  error.value = notice.value = ''
  try {
    const posting = await postingDetail(row.postingId)
    if (mode === 'reopen' && !canReopen(posting.status)) {
      error.value = '마감·일시중지·취소된 공고만 재모집할 수 있어요.'
      return
    }
    selected.value = posting
    action.value = mode
    confirmed.value = false
    newRecruitDeadline.value = ''
    attempt = null
    fields(posting)
  } catch (e) {
    error.value = errorMessage(e)
    return
  } finally {
    busy.value = false
  }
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
  const posting = selected.value
  const mode = action.value
  if (!canWrite.value || !posting || busy.value || (mode === 'delete' || mode === 'cancel') && !confirmed.value) return
  let recruitDeadline = ''
  if (mode === 'reopen') {
    if (!canReopen(posting.status)) {
      error.value = '현재 상태에서 재모집할 수 없어요.'
      return
    }
    const timestamp = Date.parse(newRecruitDeadline.value)
    if (!(timestamp > Date.now())) {
      error.value = '모집 마감은 현재 시각 이후로 정해 주세요.'
      return
    }
    recruitDeadline = new Date(timestamp).toISOString()
  }
  const values = { title: title.value.trim(), brief: brief.value.trim(), budgetMode: budget.value, budgetAmountWon: budget.value === 'AMOUNT' ? amount.value : null, deadlineMode: deadline.value, desiredCompletionDate: deadline.value === 'DATE' ? date.value : null, items: items.value.map(item => ({ ...item, title: item.title.trim(), text: item.text?.trim() ?? '' })) }
  const body = JSON.stringify([mode, posting.postingId, posting.postingRevisionId, posting.rowVersion, mode === 'reopen' ? recruitDeadline : values])
  if (attempt?.body !== body) attempt = { body, key: crypto.randomUUID() }
  busy.value = true; error.value = ''
  try {
    if (mode === 'delete') {
      const result = await deletePosting(posting, attempt.key)
      notice.value = result.outcome === 'DELETED' ? '공고를 삭제했습니다.' : '모집을 취소하고 기존 지원 이력을 보존했습니다.'
    } else if (mode === 'cancel') {
      await cancelPosting(posting, attempt.key)
      notice.value = '모집을 취소했습니다. 공고 이력은 내 공고에서 확인할 수 있습니다.'
    } else if (mode === 'reopen') {
      await reopenPosting(posting, recruitDeadline, attempt.key)
      notice.value = '새 마감으로 모집을 다시 열었어요.'
    } else {
      await revisePosting(posting, values, attempt.key)
      notice.value = '변경 사항을 저장했습니다. 핵심 조건이 바뀌면 기존 지원자에게 알림을 보냅니다.'
    }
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
    <div class="actions"><button :disabled="busy" @click="load()">새로고침</button><RouterLink v-if="canWrite" :to="{ name: 'posting-create' }" class="primary button-link"><Plus :size="17" aria-hidden="true" /> 새 공고 작성</RouterLink></div>
  </header>
  <nav class="posting-links section-switch" aria-label="공고 관리 메뉴">
    <RouterLink v-if="canWrite" :to="{ name: 'intake', query: { draft: 'new' } }" class="button-link">AI 상담으로 작성</RouterLink>
    <RouterLink :to="{ name: 'intake' }" class="button-link">저장한 의뢰 초안</RouterLink>
    <RouterLink :to="{ name: 'intake', query: { box: 'sent' } }" class="button-link">보낸 초대</RouterLink>
    <RouterLink :to="{ name: 'support-requests', query: { box: 'sent' } }" class="button-link">보낸 지원 요청</RouterLink>
  </nav>
  <p v-if="notice" role="status" class="message">{{ notice }}</p><div v-if="error && !selected" class="error"><p role="alert">{{ error }}</p><button :disabled="busy" @click="load()">다시 불러오기</button></div><p v-if="busy && !selected" role="status">공고를 불러오는 중…</p>
  <p v-if="!busy && !error && !rows.length" class="panel empty">등록한 공고가 없어요.</p>
  <div v-if="rows.length" class="gallery-grid">
    <GalleryCard v-for="row in rows" :key="row.postingId" kind="posting" heading="h2"
      :title="row.title" :badge="postingState(row.status)" :badge-state="row.status">
      <p class="gallery-meta">
        <span>{{ row.budgetAmountWon == null ? '예산 협의' : row.budgetAmountWon.toLocaleString('ko-KR') + '원' }}</span>
        <span>{{ row.desiredCompletionDate ? '완료 희망 ' + row.desiredCompletionDate : '일정 협의' }}</span>
        <span v-if="row.status === 'OPEN' && row.recruitDeadline">모집 마감 {{ formatDeadline.format(new Date(row.recruitDeadline)) }}</span>
      </p>
      <template #actions>
        <RouterLink :to="{ name: 'posting-detail', params: { id: row.postingId }, query: { from: 'postings' } }" class="button-link">공고·수정 이력</RouterLink>
        <RouterLink :to="{ name: 'posting-applicants', params: { id: row.postingId } }" class="button-link">지원자 확인 <ArrowRight :size="15" aria-hidden="true" /></RouterLink>
        <RouterLink v-if="row.status === 'OPEN'" :to="{ name: 'posting-recommendations', params: { id: row.postingId } }" class="button-link primary">AI 개발자 추천</RouterLink>
        <RouterLink :to="{ name: 'support-requests', query: { box: 'sent', posting: row.postingId } }" class="text-link">보낸 지원 요청</RouterLink>
        <button v-if="canWrite && canReopen(row.status)" type="button" :disabled="busy" @click="open(row, 'reopen', $event.currentTarget)">재모집</button>
        <template v-if="canWrite && editable(row.status)">
          <button :disabled="busy" @click="open(row, 'edit', $event.currentTarget)">수정</button>
          <button v-if="row.status === 'OPEN'" :disabled="busy" @click="open(row, 'cancel', $event.currentTarget)">모집 취소</button>
          <button class="danger-outline" :disabled="busy" @click="open(row, 'delete', $event.currentTarget)">삭제 또는 취소</button>
        </template>
      </template>
    </GalleryCard>
  </div>
  <button v-if="cursor" class="postings-more" :disabled="busy" @click="load(true)">공고 더 보기</button>
  <dialog ref="dialog" class="modal" aria-labelledby="posting-modal-title" @close="closed" @cancel="busy && $event.preventDefault()">
    <template v-if="selected">
      <div class="page-head">
        <h2 id="posting-modal-title">{{ actionTitles[action] }}</h2>
        <button type="button" aria-label="닫기" autofocus :disabled="busy" @click="dialog?.close()">닫기</button>
      </div>
      <p v-if="error" role="alert" class="error">{{ error }}</p>
      <button v-if="error" type="button" :disabled="busy" @click="reloadSelected">최신 내용 다시 불러오기</button>
      <form class="fields" @submit.prevent="submit">
        <template v-if="action === 'edit'">
          <RequestText label="공고 제목" v-model="title" :limit="160" required />
          <RequestText label="설명" v-model="brief" :rows="4" :limit="4000" required />
          <div class="form-grid">
            <label>예산<select v-model="budget" aria-label="예산"><option value="NEGOTIABLE">협의</option><option value="AMOUNT">금액 입력</option></select></label>
            <label v-if="budget === 'AMOUNT'">예산 금액(원)<input v-model.number="amount" type="number" min="1" max="999999999999999" step="1" required></label>
            <label>희망 완료일<select v-model="deadline" aria-label="희망 완료일"><option value="NEGOTIABLE">협의</option><option value="DATE">날짜 입력</option></select></label>
            <CompletionDate v-if="deadline === 'DATE'" :key="selected?.postingId" v-model="date" label="완료 희망 날짜" required />
          </div>
          <details v-if="items.length">
            <summary>요청한 기능·조건 수정</summary>
            <fieldset v-for="item in items" :key="item.itemKey" class="edit-item fields">
              <legend>{{ item.kind === 'FEATURE' ? '기능' : '조건' }}</legend>
              <RequestText label="항목 이름" v-model="item.title" required :limit="160" />
              <label>범위<select v-model="item.state"><option value="KNOWN">정해짐</option><option value="UNDECIDED">미정</option><option value="EXCLUDED">제외</option></select></label>
              <RequestText label="상세 내용" v-model="item.text" :required="item.state === 'KNOWN'" :limit="2000" :rows="2" />
            </fieldset>
          </details>
          <p class="muted">핵심 조건이 바뀌면 기존 지원자에게 알려요.</p>
        </template>
        <template v-else-if="(action === 'delete' || action === 'cancel')">
          <p><strong>{{ selected.title }}</strong></p>
          <p v-if="action === 'cancel'">새 지원을 닫고 공고 이력은 내 공고에 보관합니다.</p>
          <p v-else>지원 이력이 없으면 목록에서 삭제됩니다. 지원 이력이 있으면 모집이 취소되고 기존 이력은 유지됩니다.</p>
          <label class="check"><input v-model="confirmed" type="checkbox" required>처리 내용을 확인했습니다.</label>
        </template>
        <template v-else>
          <p><strong>{{ selected.title }}</strong></p>
          <label>새 모집 마감 (이 기기의 시간대)<input v-model="newRecruitDeadline" type="datetime-local" required></label>
          <p class="muted">재확인이 필요한 기존 지원자에게는 새 공고를 확인하라는 알림이 갑니다.</p>
        </template>
        <button :class="(action === 'delete' || action === 'cancel') ? 'danger' : 'primary'" :disabled="busy || (action === 'delete' || action === 'cancel') && !confirmed">
          {{ busy ? '처리 중…' : submitLabels[action] }}
        </button>
      </form>
    </template>
  </dialog>
</template>

<style scoped>
.postings-more { margin-top: 16px; }
.modal p { word-break: keep-all; overflow-wrap: anywhere; }
.edit-item { margin: 10px 0 0; border: 1px solid var(--border); border-radius: 8px; }
</style>

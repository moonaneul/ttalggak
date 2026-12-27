<script setup lang="ts">
import DateInput from '../DateInput.vue'
import { displayText } from "../display-label"
import HelpTip from '../HelpTip.vue'
import PostingCard from '../PostingCard.vue'
import BudgetSchedule from '../BudgetSchedule.vue'
import { computed, onMounted, ref } from 'vue'
import { ArrowRight, Plus } from 'lucide-vue-next'
import { ownPostings, postingDetail, deletePosting, revisePosting, reopenPosting, errorMessage, type Posting, type PostingItem, type Summary } from '../policy-api'
import { useAuthStore } from '../auth-store'
import { canStartTrade } from '../access'

const auth = useAuthStore()
const canWrite = computed(() => canStartTrade(auth.member))
const rows = ref<Summary[]>([]), cursor = ref<string | null>(null), busy = ref(false), error = ref(''), notice = ref('')
type PostingAction = 'edit' | 'delete' | 'reopen'
const dialog = ref<HTMLDialogElement>(), selected = ref<Posting | null>(null), action = ref<PostingAction>('edit'), confirmed = ref(false)
const title = ref(''), brief = ref(''), budget = ref<Posting['budgetMode']>('NEGOTIABLE'), amount = ref<number | null>(null), deadline = ref<Posting['deadlineMode']>('NEGOTIABLE'), date = ref('')
const items = ref<Omit<PostingItem, 'itemId'>[]>([])
const visibleTitle = computed({ get: () => displayText(title.value), set: (value: string) => { title.value = value } })
const newRecruitDeadline = ref('')
const actionTitles = { edit: '공고 수정', delete: '공고 삭제 또는 모집 취소', reopen: '공고 재모집' }
const submitLabels = { edit: '변경 사항 저장', delete: '확인하고 처리하기', reopen: '재모집 시작' }
let attempt: { body: string; key: string } | null = null
const editable = (state: string) => ['OPEN', 'PAUSED', 'EXPIRED'].includes(state)
const canReopen = (state: string) => ['EXPIRED', 'PAUSED', 'CANCELED'].includes(state)
async function load(more = false) { if (busy.value) return; busy.value = true; error.value = ''; try { const page = await ownPostings(more ? cursor.value ?? undefined : undefined); rows.value = more ? [...rows.value, ...page.items] : page.items; cursor.value = page.nextCursor } catch (e) { error.value = errorMessage(e) } finally { busy.value = false } }
function fields(p: Posting) { title.value = p.title; brief.value = p.brief; budget.value = p.budgetMode; amount.value = p.budgetAmountWon; deadline.value = p.deadlineMode; date.value = p.desiredCompletionDate ?? ''; items.value = p.items.map(({ itemId: omitted, ...item }) => item) }
async function open(row: Summary, mode: PostingAction) {
  if (busy.value) return
  busy.value = true
  error.value = notice.value = ''
  try {
    const posting = await postingDetail(row.postingId)
    if (mode === 'reopen' && !canReopen(posting.status)) {
      error.value = '모집을 마감하거나 일시 중지 또는 취소한 공고만 다시 올릴 수 있어요.'
      return
    }
    selected.value = posting
    action.value = mode
    confirmed.value = false
    newRecruitDeadline.value = ''
    attempt = null
    fields(posting)
    dialog.value?.showModal()
  } catch (e) {
    error.value = errorMessage(e)
  } finally {
    busy.value = false
  }
}
async function reloadSelected() { if (!selected.value || busy.value) return; busy.value = true; try { selected.value = await postingDetail(selected.value.postingId); fields(selected.value); attempt = null; error.value = ''; notice.value = '내용이 바뀌어 다시 불러왔어요. 확인해 주세요.' } catch (e) { error.value = errorMessage(e) } finally { busy.value = false } }
async function submit() {
  const posting = selected.value
  const mode = action.value
  if (!canWrite.value || !posting || busy.value || mode === 'delete' && !confirmed.value) return
  let recruitDeadline = ''
  if (mode === 'reopen') {
    if (!canReopen(posting.status)) {
      error.value = '지금은 모집을 다시 시작할 수 없어요.'
      return
    }
    const timestamp = Date.parse(newRecruitDeadline.value)
    if (!(timestamp > Date.now())) {
      error.value = '모집 마감일을 지금보다 늦게 정해 주세요.'
      return
    }
    recruitDeadline = new Date(timestamp).toISOString()
  }
  const values = { title: title.value.trim(), brief: brief.value.trim(), budgetMode: budget.value, budgetAmountWon: budget.value === 'AMOUNT' ? amount.value : null, deadlineMode: deadline.value, desiredCompletionDate: deadline.value === 'DATE' ? date.value : null, items: items.value.map(item => ({ ...item, title: item.title.trim(), text: item.text.trim() })) }
  const body = JSON.stringify([mode, posting.postingId, posting.postingRevisionId, posting.rowVersion, mode === 'reopen' ? recruitDeadline : values])
  if (attempt?.body !== body) attempt = { body, key: crypto.randomUUID() }
  busy.value = true; error.value = ''
  try {
    if (mode === 'delete') {
      const result = await deletePosting(posting, attempt.key)
      notice.value = result.outcome === 'DELETED' ? '공고를 삭제했어요.' : '모집을 취소했어요. 기존 지원 기록은 그대로 남아요.'
    } else if (mode === 'reopen') {
      await reopenPosting(posting, recruitDeadline, attempt.key)
      notice.value = '마감일을 바꾸고 모집을 다시 시작했어요.'
    } else {
      await revisePosting(posting, values, attempt.key)
      notice.value = '수정한 공고를 저장했어요.'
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
    <h1>내 공고</h1>
    <RouterLink v-if="canWrite" :to="{ name: 'intake', query: { draft: 'new' } }" class="primary button-link"><Plus :size="17" aria-hidden="true" /> 새 공고 작성</RouterLink>
  </header>
  <nav class="posting-links section-switch" aria-label="공고 관리 메뉴">
    <RouterLink :to="{ name: 'intake' }" class="button-link">저장한 의뢰 초안</RouterLink>
    <RouterLink :to="{ name: 'intake', query: { box: 'sent' } }" class="button-link">보낸 초대</RouterLink>
    <RouterLink :to="{ name: 'support-requests', query: { box: 'sent' } }" class="button-link">보낸 지원 요청</RouterLink>
  </nav>
  <p v-if="notice" role="status" class="message">{{ notice }}</p><div v-if="error && !selected" class="error"><p role="alert">{{ error }}</p><button :disabled="busy" @click="load()">다시 불러오기</button></div><p v-if="busy && !selected" role="status">공고를 불러오는 중…</p>
  <p v-if="!busy && !error && !rows.length" class="panel empty">등록한 공고가 없어요. <RouterLink :to="{ name:'intake',query:{ draft:'new' } }" class="text-link">의뢰 작성하기</RouterLink></p>
  <div v-if="rows.length" class="posting-list">
    <PostingCard v-for="row in rows" :key="row.postingId" :posting="row" class="posting-row" mine
      :to="{ name: 'posting-detail', params: { id: row.postingId }, query: { from: 'postings' } }">
      <footer>
        <div class="actions">
          <RouterLink :to="{ name: 'posting-applicants', params: { id: row.postingId } }" class="button-link primary">지원자 확인 <ArrowRight :size="15" aria-hidden="true" /></RouterLink>
          <RouterLink v-if="row.status === 'OPEN'" :to="{ name: 'posting-recommendations', params: { id: row.postingId } }" class="button-link">개발자 추천</RouterLink>
          <details class="posting-tools">
            <summary>공고 관리</summary>
            <div class="actions">
              <RouterLink :to="{ name: 'support-requests', query: { box: 'sent', posting: row.postingId } }" class="button-link">보낸 지원 요청</RouterLink>
              <RouterLink :to="{ name: 'posting-detail', params: { id: row.postingId }, query: { from: 'postings' } }" class="button-link">수정 이력</RouterLink>
            </div>
            <div v-if="canWrite && (canReopen(row.status) || editable(row.status))" class="actions">
              <button v-if="canReopen(row.status)" type="button" :disabled="busy" @click="open(row, 'reopen')">재모집</button>
              <template v-if="editable(row.status)">
                <button type="button" :disabled="busy" @click="open(row, 'edit')">수정</button>
                <button type="button" class="danger-outline" :disabled="busy" @click="open(row, 'delete')">삭제 또는 취소</button>
              </template>
            </div>
          </details>
        </div>
      </footer>
    </PostingCard>
  </div>
  <button v-if="cursor" class="postings-more" :disabled="busy" @click="load(true)">공고 더 보기</button>
  <dialog ref="dialog" class="modal" aria-labelledby="posting-modal-title" @close="selected = null" @cancel="busy && $event.preventDefault()">
    <template v-if="selected">
      <div class="page-head">
        <h2 id="posting-modal-title">{{ actionTitles[action] }}
          <HelpTip v-if="action !== 'delete'" label="지원자 알림">주요 조건을 바꾸면 기존 지원자에게 공고를 다시 확인해 달라고 알려요.</HelpTip>
        </h2>
        <button type="button" :disabled="busy" @click="dialog?.close(); selected = null">닫기</button>
      </div>
      <p v-if="error" role="alert" class="error">{{ error }}</p>
      <button v-if="error" type="button" :disabled="busy" @click="reloadSelected">최신 내용 다시 불러오기</button>
      <form class="fields" @submit.prevent="submit">
        <template v-if="action === 'edit'">
          <label>공고 제목<input v-model="visibleTitle" maxlength="160" required></label>
          <label>의뢰 내용<textarea v-model="brief" rows="4" maxlength="4000" required></textarea></label>
          <BudgetSchedule v-model:budget="budget" v-model:amount="amount" v-model:deadline="deadline" v-model:date="date" />
          <section v-if="items.length">
            <h3>기능과 조건</h3>
            <div v-for="(item,index) in items" :key="item.itemKey" class="edit-item fields">
              <h4>요구사항 {{ index + 1 }}</h4>
              <label>항목 이름<input v-model="item.title" required maxlength="160"></label>
              <label>범위<select v-model="item.state"><option value="KNOWN">이번 작업에 포함</option><option value="UNDECIDED">개발자와 협의</option><option value="EXCLUDED">이번 작업에서 제외</option></select></label>
              <label>상세 내용<textarea v-model="item.text" :required="item.state === 'KNOWN'" maxlength="2000" rows="2" /></label>
            </div>
          </section>
        </template>
        <template v-else-if="action === 'delete'">
          <p><strong>{{ displayText(selected.title) }}</strong></p>
          <p>지원 이력이 있으면 모집만 취소하고, 없으면 공고를 삭제해요.</p>
          <label class="check"><input v-model="confirmed" type="checkbox" required>처리 내용을 확인했습니다.</label>
        </template>
        <template v-else>
          <h3 class="reopen-title">{{ displayText(selected.title) }}</h3>
          <label class="reopen-date">새 모집 마감 일시<DateInput aria-label="새 모집 마감 일시" v-model="newRecruitDeadline" type="datetime-local" required /></label>
        </template>
        <button :class="action === 'delete' ? 'danger' : 'primary'" :disabled="busy || action === 'delete' && !confirmed">
          {{ busy ? '처리 중…' : submitLabels[action] }}
        </button>
      </form>
    </template>
  </dialog>
</template>

<style scoped>
.postings-more { margin-top: 16px; }
.posting-list { display:grid; gap:16px; min-width:0; }
.posting-row footer { display:flex; flex-wrap:wrap; gap:12px; align-items:center; justify-content:space-between; border-top:1px solid var(--border); padding-top:14px; }
.posting-row .actions { margin:0; }
.edit-item { margin:10px 0 0; border:1px solid var(--border); border-radius:8px; }
@media(max-width:680px){
  .posting-row footer .actions:first-child { width:100%; display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); }
  .posting-row footer .actions:first-child a { padding:8px; }
  .posting-row footer .actions + .actions { margin-left:auto; }
}
.edit-item { background:var(--soft); padding:15px; min-width:0; }
.edit-item legend { font-weight:bold; }
.modal .fields { gap:18px; line-height:1.6; }
.modal .edit-item { border:0; background:white; border-radius:0; padding:18px 0; border-top:1px solid var(--border); }
.modal .fields > p { margin:0; }
.team-app .modal .edit-item { background:none; border:none; padding:0; margin:20px 0 26px; gap:12px; }
.edit-item h4 { margin:0; color:var(--muted); font-size:14px; }
.team-app dialog form { gap:20px; line-height:1.65; }
.team-app dialog form p { margin:0; }
.reopen-title { margin:4px 0 10px; font-size:18px; }
.team-app .reopen-date { gap:12px; }
.reopen-date + .muted { font-size:14px; margin:4px 0 16px; line-height:1.65; }
.team-app form:has(.reopen-date) { gap:18px; }
.team-app form:has(.reopen-date) > button { justify-self:end; }
.posting-tools { flex:1 0 100%; }
.posting-tools summary { cursor:pointer; font-size:14px; font-weight:600; color:var(--muted); padding-block:8px; }
.posting-tools .actions { margin-top:8px; }
.team-app form label.reopen-date { display:flex; flex-wrap:wrap; align-items:center; gap:12px 20px; }
.team-app .reopen-date input { width:min(100%,238px); min-width:0; }
</style>

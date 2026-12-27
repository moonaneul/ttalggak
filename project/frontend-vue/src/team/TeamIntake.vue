<script setup lang="ts">
import { displayName, displayText } from "./display-label"
import { stackNeeds } from './recommendations/fit'
import BudgetSchedule from './BudgetSchedule.vue'
import HelpTip from "./HelpTip.vue"
import DocumentPanel from './DocumentPanel.vue'
import InvitationRequirements from './InvitationRequirements.vue'
import { ArrowRight, CircleCheck, FilePlus2, Plus } from 'lucide-vue-next'
import { computed, inject, nextTick, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ApiError } from './change-api'
import { useAuthStore } from './auth-store'
import { canStartTrade } from './access'
import { publish } from './recruitment'
import { decideInvitation, getDraft, getInvitation, invite, listDrafts, listInvitations, saveDraft } from './intake-api'
import type { DraftInput, IntakeDraft, Invitation, RequestItem } from './intake-api'
import ConsultPanel from './ConsultPanel.vue'
import RecruitmentMode from './RecruitmentMode.vue'
import { answerSource, readReceipt, recruitmentStatus, type Receipt } from './intake-status'
const receipt = ref<Receipt>([])
const editor = ref<HTMLFormElement>()
const consulting = ref(false)
const blankItem = (): RequestItem => ({
  itemId: null, itemKey: null, title: '', text: '', kind: 'FEATURE', audience: 'COMMON', state: 'KNOWN',
})
const blankDraft = (): DraftInput => ({
  title: '', brief: '', items: [], budgetMode: 'NEGOTIABLE', budgetAmountWon: null,
  deadlineMode: 'NEGOTIABLE', desiredCompletionDate: null,
})
const auth = useAuthStore()
const canWrite = computed(() => canStartTrade(auth.member))
const drafts = ref<Awaited<ReturnType<typeof listDrafts>>['items']>([])
const draftCursor = ref<string | null>(null)
const invitations = ref<Invitation[]>([])
const invitationCursor = ref<string | null>(null)
const route = useRoute()
const router = useRouter()
const pinSavedDraft = inject<(id: string) => Promise<void>>('pinSavedDraft')
const requestDeveloper = typeof route.query.requestDeveloper === 'string'
  && /^[1-9][0-9]{0,18}$/.test(route.query.requestDeveloper) ? route.query.requestDeveloper : undefined
const directoryQuery = typeof route.query.q === 'string' ? route.query.q.slice(0, 100) : undefined
const requestedInvitation = route.query.invitation
const invitationId = typeof requestedInvitation === 'string' && /^[1-9][0-9]{0,18}$/.test(requestedInvitation)
  ? requestedInvitation : undefined
const linkedInvitation = ref<HTMLElement>()
const draftTitle = ref<HTMLInputElement>()
const inInbox = Boolean(invitationId || route.query.box || route.query.section === 'invitations')
const inviteSent = ref(false)
const publishedPostingId = ref<string | null>(null)
const publishMode = ref<'public' | 'direct' | null>('public')
const box = route.query.box === 'sent' ? 'SENT' : 'RECEIVED'
const inboxTitle = box === 'SENT' ? '보낸 초대' : '받은 초대'
const draft = ref<IntakeDraft | null>(null)
const discardAnswers = ref(false)
watch(draft, () => { discardAnswers.value = false })
const editing = ref(false)
const form = ref(blankDraft())
const stackPreview = computed(() => stackNeeds(form.value))
const visibleTitle = computed({ get: () => displayText(form.value.title), set: (value: string) => { form.value.title = value } })
const invitee = ref('')
const inviteError = ref('')
watch([invitee, publishMode], () => { inviteError.value = '' })
const busy = ref(false)
const error = ref('')
const message = ref('')
const saveNotice = ref(false)
const stale = ref(false)
let pending: { signature: string; key: string } | undefined

const dirty = computed(() => !!draft.value && (discardAnswers.value || JSON.stringify(inputFor(draft.value)) !== JSON.stringify(form.value)))
const editingItem = ref(-1)
function readyItem(item: RequestItem) {
  return !!item.title.trim() && (item.state !== 'KNOWN' || !!item.text.trim())
}
async function locate(index: number, field = 'input') {
  editingItem.value = index
  await nextTick()
  const target = editor.value?.querySelector<HTMLElement>('[data-item="' + index + '"] ' + field)
  target?.scrollIntoView({ block: 'center' })
  target?.focus({ preventScroll: true })
}
async function addFeature() {
  if (form.value.items.length >= 50) return
  const incomplete = form.value.items.findIndex(item => !readyItem(item))
  if (incomplete >= 0) return locate(incomplete)
  form.value.items.push(blankItem())
  await nextTick()
  locate(form.value.items.length - 1)
}
const recruitment = ref<HTMLElement>()
const reviewing = ref(false)
const preview = ref<HTMLElement>()
function showSuggestions() {
  const target = document.querySelector<HTMLElement>('.consultation-card .proposal input') ?? document.querySelector<HTMLElement>('.consultation-card button')
  target?.focus()
}
const reviewChecked = ref(false)
const unlinked = ref<IntakeDraft['consultationAnswers']>([])
const answerCheckPending = ref(false)
let checkId = 0
watch(() => draft.value?.draftId, () => { reviewing.value = false })
watch([draft, dirty, receipt], async () => {
  const id = ++checkId
  reviewChecked.value = false
  answerCheckPending.value = true
  const rows = (draft.value?.consultationAnswers ?? []).filter(a => !['q-budget','q-delivery_date'].includes(a.questionId))
  unlinked.value = rows
  try {
    const refs = await Promise.all(rows.map(a => a.aiRunId && crypto.subtle ? answerSource(a.aiRunId, a.questionId) : ''))
    if (id === checkId && !dirty.value) unlinked.value = rows.filter((_, i) =>
      !refs[i] || !receipt.value.some(r => r.refs.includes(refs[i])))
  } finally { if (id === checkId) answerCheckPending.value = false }
})
async function reviewPosting() {
  if (stale.value || !draft.value?.editable || dirty.value || !canWrite.value) return
  publishMode.value = 'public'
  reviewing.value = true
  await nextTick()
  preview.value?.focus({ preventScroll:true })
  preview.value?.scrollIntoView({ block:'start' })
}
async function reviewReply(text: string) {
  if (!canWrite.value || busy.value || consulting.value || stale.value || dirty.value ||
      !draft.value?.editable || form.value.items.length >= 50 || !text.trim() || text.length > 2000 ||
      !draft.value.consultationAnswers.some(a => a.answerText === text && !['q-budget','q-delivery_date'].includes(a.questionId))) return
  const existing = form.value.items.findIndex(item => item.text.trim() === text.trim())
  if (existing >= 0) return locate(existing)
  form.value.items.push({ ...blankItem(), state: 'UNDECIDED', text: text.trim() })
  reviewChecked.value = false
  await locate(form.value.items.length - 1)
}
async function extraTask(text: string) {
  if (!text.trim() || form.value.items.length >= 50 || busy.value || !draft.value?.editable || stale.value) return
  form.value.items.push({ ...blankItem(), title: '추가 요청', text: text.trim() })
  reviewing.value = true
  await locate(form.value.items.length - 1)
}
function consultationUpdated(updated: IntakeDraft, rows: Receipt) {
  if (updated.draftId !== draft.value?.draftId) return
  draft.value = updated
  form.value = inputFor(updated)
  receipt.value = rows
  inviteSent.value = false
  error.value = message.value = ''
}
const states: Record<string, string> = {
  PENDING: '응답 대기', ACCEPTED: '수락', DECLINED: '거절', CANCELED: '취소', EXPIRED: '기한 지남',
}
function inputFor(value: IntakeDraft): DraftInput {
  const { title, brief, items, budgetMode, budgetAmountWon, deadlineMode, desiredCompletionDate } = value
  return { title, brief, items: items.map(item => ({ ...item })), budgetMode, budgetAmountWon, deadlineMode, desiredCompletionDate }
}
function key(action: string, input: unknown) {
  const signature = JSON.stringify([action, input])
  if (pending?.signature !== signature) pending = { signature, key: crypto.randomUUID() }
  return pending.key
}
async function run(operation: () => Promise<void>) {
  if (busy.value) return
  busy.value = true
  saveNotice.value = false
  message.value = error.value = ''
  try { await operation() }
  catch (cause) {
    const code = cause instanceof ApiError ? cause.code : ''
    stale.value ||= ['STALE_REVISION', 'IDEMPOTENCY_EXPIRED'].includes(code)
    error.value = ({
      RESOURCE_NOT_FOUND: '해당 초대를 열 수 없어요. 초대함을 확인해 주세요.',
      STALE_REVISION: '다른 곳에서 초안을 수정했어요. 다시 열어 확인해 주세요.',
      STATE_CONFLICT: '진행 중인 초대나 저장한 초안을 먼저 확인해 주세요.',
      VALIDATION_FAILED: '작성 내용이나 개발자 로그인 아이디를 확인해 주세요.',
    } as Record<string, string>)[code] ?? '요청을 처리하지 못했어요. 현재 상태를 다시 확인해 주세요.'
  } finally { busy.value = false }
}
async function loadDrafts(append = false) {
  const page = await listDrafts(append ? draftCursor.value ?? undefined : undefined)
  drafts.value = append ? [...drafts.value, ...page.items] : page.items
  draftCursor.value = page.nextCursor
}
async function loadInvitations(append = false) {
  const page = await listInvitations(box, append ? invitationCursor.value ?? undefined : undefined)
  invitations.value = append ? [...invitations.value, ...page.items] : page.items
  invitationCursor.value = page.nextCursor
}
async function openLinkedInvitation(id: string) {
  const row = await getInvitation(id)
  const participant = box === 'SENT' ? row.senderId : row.recipientId
  if (participant !== auth.member?.memberId) throw new ApiError(404, 'RESOURCE_NOT_FOUND')
  invitations.value = [row]
}

onMounted(async () => {
  await run(async () => {
    if (invitationId) await openLinkedInvitation(invitationId)
    else if (inInbox) await loadInvitations()
    else await loadDrafts()
  })
  if (!inInbox && canWrite.value) {
    const requested = route.query.draft
    if (requested === 'new') newDraft()
    else if (typeof requested === 'string' && /^[1-9]\d*$/.test(requested)) await editDraft(requested)
  }
  if (invitationId && invitations.value.length) {
    await nextTick()
    linkedInvitation.value?.focus()
  }
})
function openEditor(id?: string) {
  return router.replace({ query: { ...route.query, draft: id } })
}
function newDraft() {
  editingItem.value = -1
  inviteSent.value = false
  publishedPostingId.value = null
  editing.value = true
  invitee.value = deadline.value = ''
  receipt.value = []
  draft.value = null
  form.value = blankDraft()
  stale.value = false
  publishMode.value = 'public'
  void nextTick(() => draftTitle.value?.focus())
}
function editDraft(id: string) {
  editingItem.value = -1
  return run(async () => {
    draft.value = await getDraft(id)
    invitee.value = deadline.value = ''
    receipt.value = readReceipt(draft.value)
    inviteSent.value = false
    publishedPostingId.value = null
    form.value = inputFor(draft.value)
    editing.value = true
    stale.value = false
    publishMode.value = 'public'
    await nextTick()
    draftTitle.value?.focus()
  })
}
async function persistDraft() {
  if (stale.value || !canWrite.value || draft.value?.editable === false) return false
  if (draft.value && !dirty.value) return true
  if (!editor.value?.reportValidity()) return false
  const input = {
    ...(discardAnswers.value && draft.value?.appliedSources ? { discardConsultationAnswers: true } : {}),
    ...form.value, title: form.value.title.trim(), brief: form.value.brief.trim(),
    items: form.value.items.map(item => ({ ...item, title: item.title.trim(), text: item.text.trim() })),
    budgetAmountWon: form.value.budgetMode === 'AMOUNT' ? form.value.budgetAmountWon : null,
    desiredCompletionDate: form.value.deadlineMode === 'DATE' ? form.value.desiredCompletionDate : null,
  }
  const incomplete = input.items.findIndex(item => !readyItem(item))
  if (incomplete >= 0) void locate(incomplete)
  if (!input.title || !input.brief || input.items.some(item => !item.title || (item.state === 'KNOWN' && !item.text))) {
    error.value = '의뢰 제목과 내용, 작업 이름을 적어 주세요. 포함할 작업은 설명도 필요해요.'
    return false
  }
  const resumeReview = publishMode.value === 'public' && draft.value && !recruitmentStatus(draft.value.items).canPublish
  const creating = !draft.value
  draft.value = await saveDraft(draft.value, input, key('draft', [draft.value?.draftId, draft.value?.rowVersion, input]))
  if (creating && editor.value) await pinSavedDraft?.(draft.value.draftId)
  if (resumeReview && recruitmentStatus(draft.value.items).canPublish) {
    try { sessionStorage.setItem('consult-end:' + draft.value.draftId, String(draft.value.rowVersion)) } catch { /* optional */ }
  }
  form.value = inputFor(draft.value)
  receipt.value = readReceipt(draft.value)
  inviteSent.value = false
  pending = undefined
  await loadDrafts()
  saveNotice.value = true
  return true
}
function save() {
  return run(async () => { await persistDraft() })
}
function prepareConsultation() {
  return run(async () => {
    if (await persistDraft()) {
      await nextTick()
      document.querySelector('.consultation-card')?.scrollIntoView({ block: 'start' })
    }
  })
}
const deadline = ref('')
const confirmed = ref(false)
watch([draft, dirty, deadline, publishMode], () => { confirmed.value = false })
function publishDraft() {
  if (answerCheckPending.value || (unlinked.value.length && !reviewChecked.value)) {
    reviewing.value = true
    void nextTick(() => preview.value?.scrollIntoView({ block: 'start' }))
    return
  }
  if (draft.value?.editable === false || stale.value || !confirmed.value || !recruitmentStatus(form.value.items).canPublish || publishMode.value !== 'public' || !canWrite.value) return
  if (!(Date.parse(deadline.value) > Date.now())) {
    error.value = '모집 마감일을 지금보다 늦게 정해 주세요.'
    return
  }
  return run(async () => {
    if (!await persistDraft()) return
    const selected = draft.value!
    const posting = await publish(selected, deadline.value, key('publish', [selected.draftId, selected.rowVersion, deadline.value]))
    draft.value = { ...selected, editable: false }
    inviteSent.value = false
    publishedPostingId.value = posting.postingId
    pending = undefined
    if (requestDeveloper) {
      await router.push({ name: 'developer-portfolio', params: { memberId: requestDeveloper },
        query: { from: 'directory', q: directoryQuery, request: 'yes', requestPosting: posting.postingId } })
      return
    }
    message.value = '공고를 등록했어요.'
    await loadDrafts()
  })
}
function sendInvite() {
  inviteError.value = ''
  const loginId = invitee.value.trim()
  if (loginId && loginId === auth.member?.loginId) {
    inviteError.value = '본인에게는 보낼 수 없어요. 초대할 개발자의 아이디를 입력해 주세요.'
    return
  }
  if (draft.value?.editable === false || !canWrite.value || stale.value || inviteSent.value || !recruitmentStatus(form.value.items).direct || publishMode.value !== 'direct' || !loginId) return
  return run(async () => {
    try {
      if (!await persistDraft()) return
      const selected = draft.value!
      await invite(selected, loginId, key('invite', [selected.draftId, selected.rowVersion, loginId]))
    } catch (cause) {
      if (!(cause instanceof ApiError) || cause.code !== 'VALIDATION_FAILED') throw cause
      inviteError.value = '초대를 보낼 수 없어요. 상대의 아이디를 대소문자까지 정확히 입력했는지 확인해 주세요. 본인에게는 보낼 수 없어요.'
      return
    }
    pending = undefined
    invitee.value = ''
    inviteSent.value = true
    message.value = loginId + ' 님에게 초대를 보냈어요. 수락 전까지 보낸 초대에서 취소할 수 있어요.'
  })
}
function decide(row: Invitation, action: 'accept' | 'decline' | 'cancel') {
  if (action === 'accept' && !canWrite.value) return
  return run(async () => {
    const updated = await decideInvitation(row, action, key(action, [row.invitationId, row.snapshotHash]))
    invitations.value = invitations.value.map(item => item.invitationId === updated.invitationId ? updated : item)
    pending = undefined
    message.value = {
      accept: updated.workspaceId ? '초대를 수락했어요. 이제 계약을 협의할 수 있어요.' : '초대를 수락했어요.',
      decline: '초대를 거절했어요.',
      cancel: '초대를 취소했어요.',
    }[action]
  })
}
</script>

<template>
  <div class="intake-page">
    <header class="page-head">
      <h1><template v-if="inInbox">{{ inboxTitle }}</template><HelpTip v-else label="의뢰 작성"><template #anchor>의뢰 초안</template>의뢰를 작성하고 바로 공고를 등록할 수 있어요. AI 상담은 선택 사항이에요.</HelpTip></h1>
      <button v-if="!inInbox && (!editing || draft?.editable === false) && canWrite" class="primary" type="button" :disabled="busy || consulting" @click="newDraft">
        <Plus :size="17" aria-hidden="true" /> 새 의뢰 작성
      </button>
    </header>
    <p v-if="error" class="error" role="alert">{{ error }}</p>
    <p v-if="message" class="message" role="status">{{ message }}</p>

    <section v-if="!inInbox">
      <template v-if="!editing">
        <div v-if="!busy && !error && !drafts.length" class="panel empty">
          <FilePlus2 :size="28" aria-hidden="true" /><h2>저장한 의뢰 초안이 없어요</h2>
        </div>
        <ul v-if="drafts.length" class="draft-list">
          <li v-for="item in drafts" :key="item.draftId">
            <button type="button" :disabled="busy || consulting" @click="openEditor(item.draftId)">
              <span class="badge" :data-state="item.editable ? 'DEVELOPING' : 'DRAFT'">{{ item.editable ? '작성 중' : '읽기 전용' }}</span>
              <strong>{{ displayText(item.title || '제목 없는 초안') }}</strong> <ArrowRight :size="16" aria-hidden="true" />
            </button>
          </li>
        </ul>
        <button v-if="draftCursor" type="button" :disabled="busy" @click="run(() => loadDrafts(true))">초안 더 보기</button>
      </template>
      <div v-else class="draft-steps">
        <section class="intake-block"><header class="section-heading">
          <h2>{{ draft ? '의뢰 내용' : '새 의뢰 작성' }}</h2>
          <HelpTip label="내 의뢰 초안"><template #anchor><button type="button" :disabled="busy || consulting" @click="openEditor()">내 의뢰 초안</button></template>이전에 저장한 의뢰를 모아 봐요. 같은 초안을 수정하면 최근 저장 내용으로 갱신돼요.</HelpTip>
        </header>
        <form id="intake-editor" ref="editor" @submit.prevent="save">
          <fieldset :disabled="busy || consulting || stale || !canWrite || draft?.editable === false">

            <label>의뢰 제목<input placeholder="예: 공방 수업 예약 페이지 제작" ref="draftTitle" v-model="visibleTitle" required maxlength="160"></label>
            <label>의뢰 내용<textarea placeholder="어떤 일을 맡기고 싶은지, 누가 사용할지 적어 주세요." v-model="form.brief" required maxlength="4000" rows="3"></textarea></label>
            <BudgetSchedule v-model:budget="form.budgetMode" v-model:amount="form.budgetAmountWon"
              v-model:deadline="form.deadlineMode" v-model:date="form.desiredCompletionDate" />
            <div class="work-list">
              <div class="workflow-bar">
                <h3><HelpTip label="작업 추가"><template #anchor>맡길 작업 <span v-if="form.items.length" class="work-count">{{ form.items.length }}개</span></template>직접 작업을 추가하거나 AI 상담에서 제안한 작업을 선택해요.</HelpTip></h3>
                <button v-if="draft?.editable !== false" type="button" :disabled="form.items.length >= 50" @click="addFeature">+ 작업 추가</button>
              </div>

              <div v-for="(item,index) in form.items" :key="index" :data-item="index" class="work-entry">
                <div v-if="editingItem !== index" class="work-summary">
                  <span class="badge" :data-state="item.state === 'KNOWN' ? 'COMPLETE' : item.state === 'UNDECIDED' ? 'PENDING' : 'CANCELED'">{{ item.state === 'KNOWN' ? '포함' : item.state === 'UNDECIDED' ? '협의 필요' : '제외' }}</span>
                  <div><strong>{{ displayText(item.title || '새 작업') }}</strong><p v-if="item.text">{{ item.text }}</p></div>
                  <button type="button" v-if="draft?.editable !== false" @click="locate(index)">수정</button>
                </div>
                <div v-else class="work-editor fields">
                  <label>무엇을 만들까요?<input v-model="item.title" placeholder="예) 예약 날짜와 시간 선택" required maxlength="160"></label>
                  <label>어떻게 동작해야 하나요?<textarea v-model="item.text" placeholder="예) 예약이 꽉 찬 시간은 선택할 수 없어요." :required="item.state === 'KNOWN'" rows="2" maxlength="2000"></textarea></label>
                  <div class="term-grid">
                    <label>작업 종류<select data-kind v-model="item.kind"><option value="FEATURE">만들 기능</option><option value="CONDITION">지켜야 할 조건</option></select></label>
                    <label>누가 사용하나요?<select v-model="item.audience"><option value="COMMON">모두</option><option value="CUSTOMER">고객</option><option value="OWNER">운영자</option></select></label>
                  </div>
                  <label>이번에 맡길 범위<select v-model="item.state">
                    <option value="KNOWN">이번 작업에 포함해요</option>
                    <option value="UNDECIDED">개발자와 상의해서 정할게요</option>
                    <option value="EXCLUDED">이번 작업에서는 빼 주세요</option>
                  </select></label>
                  <div class="workflow-bar">
                    <button type="button" class="danger-outline" @click="form.items.splice(index,1); editingItem=-1">삭제</button>
                    <button type="button" class="primary" :disabled="!readyItem(item)" @click="editingItem=-1">입력 완료</button>
                  </div>
                </div>
              </div>
            </div>
            <template v-if="draft?.consultationAnswers?.length">
              <label v-if="draft.appliedSources" class="inline">
                <input type="checkbox" v-model="discardAnswers">저장할 때 이전 상담 답변 {{ draft.consultationAnswers.length }}개 지우기
              </label>
              <p v-else-if="dirty" class="muted">저장하면 기존 상담 답변이 지워져요.</p>
            </template>
          </fieldset>
        </form>
        <footer class="draft-footer">
          <span role="status" class="draft-saved">
            <template v-if="saveNotice && draft?.editable && !dirty && !stale && !error">
              <CircleCheck :size="17" aria-hidden="true" /> 의뢰 초안을 저장했어요.
            </template>
          </span>
          <DocumentPanel v-if="editing && draft" :key="draft.draftId" scope="draft" :target-id="draft.draftId" :upload-disabled="!draft.editable" />
          <button v-if="draft?.editable !== false" class="button primary" form="intake-editor" type="submit"
            :disabled="busy || consulting || stale || !canWrite || (!!draft && !dirty)">의뢰 초안 저장</button>
        </footer>
        </section>
        <div v-if="canWrite && draft?.editable !== false && (!draft || dirty)" class="intake-block">
          <h2>AI 의뢰 상담 (선택)</h2>
          <p>상담 없이도 아래에서 공고를 등록할 수 있어요. 상담을 원하면 작성한 내용을 자동 저장하고 시작해요.</p>
          <button type="button" :disabled="busy || consulting || stale" @click="prepareConsultation">AI 상담으로 작업 정리</button>
        </div>
        <ConsultPanel v-show="publishMode !== 'direct'" v-if="editing && draft?.editable && !dirty && !stale && canWrite" :key="draft.draftId"
          :draft="draft" :receipt="receipt" @review="reviewPosting" @extra="extraTask" @reply="reviewReply" @working="consulting = $event" @updated="consultationUpdated" @locate="locate" />
        <section v-if="editing && draft?.editable && canWrite && publishMode === 'public' && (reviewing || unlinked.length)"
          ref="preview" tabindex="-1" class="intake-block posting-preview" aria-label="공고 미리보기">
          <template v-if="reviewing">
            <header class="preview-heading">
              <h2>공고 미리보기</h2>
              <h3>{{ visibleTitle }}</h3>
            </header>
            <dl class="preview-facts">
              <div><dt>예산</dt><dd>{{ form.budgetMode === 'AMOUNT' ? (form.budgetAmountWon == null ? '미입력' : form.budgetAmountWon.toLocaleString('ko-KR') + '원') : '협의' }}</dd></div>
              <div><dt>희망 납기</dt><dd>{{ form.deadlineMode === 'DATE' ? form.desiredCompletionDate || '미입력' : '협의' }}</dd></div>
            </dl>
            <div class="preview-brief">
              <h3>의뢰 내용</h3>
              <p>{{ form.brief }}</p>
            </div>
            <div v-if="stackPreview.length" class="preview-brief">
              <h3>개발자 추천에 참고할 기술</h3>
              <p v-for="group in stackPreview" :key="group.name">{{ group.explicit ? '공고에 기재' : group.name + ' 예상' }} · {{ group.options.join(' 또는 ') }}</p>
              <small>예상 기술은 후보를 비교할 때만 참고해요. 필수 조건으로 등록되지 않아요.</small>
            </div>
            <div class="preview-work">
              <h3>맡길 작업 <span class="badge">{{ form.items.length }}개</span></h3>
              <div v-if="!form.items.length" class="preview-empty">
                <p>아직 반영된 작업이 없어요. AI 제안을 선택하거나 직접 추가해 주세요.</p>
                <div class="preview-actions">
                  <button v-if="!dirty" type="button" @click="showSuggestions">AI 상담으로 돌아가기</button>
                  <button type="button" class="primary" :disabled="busy || consulting || stale" @click="addFeature"><Plus :size="16" aria-hidden="true" /> 작업 추가</button>
                </div>
              </div>
              <article v-for="(item,i) in form.items" :key="i">
                <div class="preview-row">
                  <strong>{{ item.title || '제목 미입력' }}</strong>
                  <span class="badge" :data-state="item.state">{{ item.state === 'EXCLUDED' ? '제외' : item.state === 'KNOWN' ? '정해짐' : '미정' }}</span>
                </div>
                <p v-if="item.text">{{ item.text }}</p>
                <button type="button" class="text-link" @click="locate(i)">작업 수정</button>
              </article>
            </div>
          </template>
          <div v-if="unlinked.length" class="unlinked" role="status">
            <strong>공고 반영 여부를 확인해 주세요</strong>
            <p>작업과 연결을 확인하지 못한 답변이에요. 답변 원문은 자동 공개되지 않아요.</p>
            <div v-for="a in unlinked" :key="a.questionId" class="unlinked-row">
                <p>{{ a.questionText }}<br><b>{{ a.answerText }}</b></p>
                <button v-if="!dirty && form.items.length < 50 && a.answerText.length <= 2000" type="button"
                  :disabled="busy || consulting || stale || answerCheckPending" @click="reviewReply(a.answerText)">답변을 작업으로 편집</button>
              </div>
            <label><input v-model="reviewChecked" type="checkbox" :disabled="answerCheckPending"> 필요한 내용을 직접 반영했거나 이번 공고에서 제외할게요.</label>
          </div>
          <button v-if="reviewing && recruitmentStatus(form.items).canPublish" type="button" class="primary preview-next"
            @click="recruitment?.scrollIntoView({block:'center'})">모집 설정으로 이동</button>
        </section>
        <section v-if="canWrite && draft?.editable !== false" ref="recruitment" class="intake-block recruiting">
        <RecruitmentMode v-model:mode="publishMode" v-model:deadline="deadline"
          v-model:confirmed="confirmed" v-model:invitee="invitee" :items="form.items" :busy="busy || consulting"
          :dirty="dirty" :stale="stale" :request-developer="!!requestDeveloper" :invite-sent="inviteSent" :invite-error="inviteError"
          @locate="locate" @add="addFeature" @save="editor?.requestSubmit()" @publish="publishDraft" @invite="sendInvite" />
        <RouterLink v-if="inviteSent" :to="{ name: 'intake', query: { box: 'sent' } }" class="button-link sent-link">보낸 초대 확인 및 취소</RouterLink>
        </section>
        <p v-if="draft && !draft.editable" class="muted">공고 게시나 초대 수락 후에는 모집 방식을 바꿀 수 없어요.</p>
        <div v-if="draft && !draft.editable" class="actions">
          <RouterLink v-if="publishedPostingId" :to="{ name: 'posting-detail', params: { id: publishedPostingId }, query: { from: 'postings' } }" class="button-link primary">등록한 공고 확인</RouterLink>
          <RouterLink :to="{ name: 'postings' }" class="button-link">내 공고 보기</RouterLink>
          <RouterLink :to="{ name: 'intake', query: { box: 'sent' } }" class="button-link">보낸 초대 보기</RouterLink>
        </div>
      </div>
    </section>
    <section v-if="inInbox" ref="linkedInvitation" class="account-panel" :aria-label="inboxTitle" tabindex="-1">
      <RouterLink v-if="invitationId" :to="{ name: 'intake', query: { box: box === 'SENT' ? 'sent' : 'received' } }" class="text-link">전체 초대 보기</RouterLink>
      <p v-else-if="box === 'RECEIVED' && auth.member" class="muted">초대용 아이디 <strong>{{ auth.member.loginId }}</strong></p>
      <p v-if="!busy && !error && !invitations.length">아직 초대가 없어요.</p>
      <article class="panel invitation-card" v-for="row in invitations" :key="row.invitationId">
        <div class="section-heading"><h3>{{ displayText(row.draftSnapshot.title) }}</h3>
          <span class="badge" :data-state="row.status">{{ states[row.status] ?? row.status }}</span>
          </div>
        <div class="invitation-meta">
          <div v-if="box === 'RECEIVED'"><small>{{ row.senderSide === 'DEVELOPER' ? '개발자' : '의뢰인' }}</small><strong>{{ displayName(row.senderNickname ?? '#' + row.senderId) }}</strong></div>
          <div><small>계약 방식</small><strong>{{ row.entryMode === 'REGISTER_EXISTING' ? '기존 계약 등록' : '새 계약 협의' }}</strong></div>
          <div v-if="row.status === 'PENDING'"><small>응답 기한</small><strong>{{ new Date(row.expiresAt).toLocaleString('ko-KR', { timeZone: 'Asia/Seoul', dateStyle:'medium',timeStyle:'short' }) }}</strong></div>
        </div>
        <template v-if="(row.senderId === auth.member?.memberId || row.status === 'ACCEPTED') && row.draftSnapshot.items">
          <div v-if="row.draftSnapshot.brief" class="info-block"><strong>의뢰 내용</strong>{{ row.draftSnapshot.brief }}</div>
          <InvitationRequirements :items="row.draftSnapshot.items" />
        </template>
        <p v-else class="muted">초대 수락 후 의뢰 내용 공개</p>
        <RouterLink v-if="row.workspaceId" class="button-link primary" :to="{ name: 'initial-contract', params: { id: row.invitationId }, query: { workspace: row.workspaceId } }">계약 협의 열기</RouterLink>
        <template v-else-if="row.status === 'PENDING' && row.basisCurrent">
          <div v-if="box === 'RECEIVED'" class="actions invite-decision">
            <button v-if="canWrite" class="button primary" type="button" :disabled="busy" @click="decide(row, 'accept')">수락하고 협의 시작</button>
            <button class="button" type="button" :disabled="busy" @click="decide(row, 'decline')">초대 거절</button>
          </div>
          <button v-else class="button" type="button" :disabled="busy" @click="decide(row, 'cancel')">초대 취소</button>
        </template>
      </article>
      <button v-if="invitationCursor" class="button" type="button" :disabled="busy" @click="run(() => loadInvitations(true))">초대 더 보기</button>
    </section>
  </div>
</template>
<style scoped>
.sent-link { margin-bottom: 12px; }
.intake-page { max-width: 900px; overflow-wrap: anywhere; }
.intake-page fieldset, .intake-page article { display: grid; gap: 12px; min-width: 0; }
.intake-page form > fieldset { margin: 0; border: 0; padding: 0; }
.intake-page fieldset fieldset { border: 1px solid var(--border); border-radius: 8px; }
.intake-page fieldset button { justify-self: start; }
.intake-page article { padding-top: 15px; border-top: 1px solid var(--border); }
.draft-list { display: grid; gap: 8px; list-style: none; padding: 0; margin: 0 0 14px; }
.draft-list button { width: 100%; justify-content: space-between; padding: 13px 15px; text-align: left; }
.intake-page [data-item]:focus-within { border-color:var(--ink); }
@media (min-width:680px) { .intake-page [data-item] .form-grid { grid-template-columns:repeat(3,minmax(0,1fr)); } }

.intake-page form > fieldset { gap:20px; }
.intake-page legend { font-weight:750; padding:0 6px; }
.intake-page article { padding:20px; gap:10px; }
.intake-page article :is(p,h3) { margin:0; }
.intake-page article > :is(button,a) { justify-self:end; }
.draft-list button { display:grid; grid-template-columns:auto 1fr auto; gap:14px; min-height:76px; }
.draft-list strong { font-size:16px; overflow-wrap:anywhere; }
.work-list { border-block:1px solid var(--border); padding:18px 0; display:grid; gap:14px; }
.work-list :is(h3,p) { margin:0; }
.work-entry { border-top:1px solid var(--border); padding-top:14px; }
.work-summary { display:grid; grid-template-columns:auto minmax(0,1fr) auto; align-items:start; gap:14px; }
.work-summary p { font-size:14px; color:var(--muted); margin-top:6px; white-space:pre-wrap; }
.work-editor { padding:18px; border-radius:12px; background:var(--soft); }
.work-summary button { font-size:13px; min-height:34px; }
.draft-steps { display:grid; gap:24px; }
.intake-block,.team-app .draft-steps :deep(.consultation-card) { min-width:0; margin:0; padding:clamp(18px,3vw,32px); border-radius:16px; border:1px solid var(--border); background:white; }
.intake-block > header { margin-bottom:18px; }
.intake-block.recruiting :deep(.publish-controls) { border:0; padding:0; }
.team-app .draft-steps :deep(.consultation-card) { border-top:4px solid #bd5725; }
.team-app .draft-list { margin-top:18px; gap:14px; }
.draft-list li button { padding:20px; border-radius:14px; }
.team-app .invitation-card { display:grid; gap:18px; margin:0; }
.invitation-card h3 { font-size:21px; }
.invitation-meta { grid-template-columns:repeat(auto-fit,minmax(min(160px,100%),1fr)); background:var(--soft); border-radius:10px; padding:16px; }
.invitation-meta small { display:block; color:var(--muted); font-size:13px; margin-bottom:6px; }
.invitation-meta strong { font-size:16px; }
.invitation-card > button,.invitation-card > a { justify-self:end; }
.invitation-card .actions { justify-content:flex-end; margin:0; }
.team-app .draft-steps { gap:32px; }
.team-app .draft-steps > .intake-block { border-top:4px solid #303540; }
.team-app .draft-steps > .recruiting { border-top-color:#226d59; }
.team-app .intake-block h2 { font-size:21px; }
.team-app .work-list > .workflow-bar { display:flex; align-items:center; justify-content:space-between; gap:8px; flex-wrap:wrap; }
.team-app .work-list > .workflow-bar button { margin-left:auto; }
.team-app .draft-footer { display:flex; flex-wrap:wrap; justify-content:flex-end; align-items:center; gap:10px; padding-top:20px; }
.team-app .draft-footer :deep(.open-files) { margin:0; }
.team-app .invitation-card .invite-decision { margin:0; justify-content:flex-end; align-self:start; }
.team-app .invitation-card:has(.invite-decision) { gap:14px; }
.team-app .invitation-card .invite-decision { grid-row:2; }
.invitation-card:has(.invite-decision) > p.muted { font-size:14px; text-align:right; }
.team-app .work-count { margin-left:8px; font-size:16px; color:var(--muted); font-weight:600; }
.team-app .invitation-card .invitation-meta { display:flex; flex-wrap:wrap; gap:12px 28px; line-height:1.6; }
.invitation-meta > div { display:flex; align-items:baseline; gap:10px; min-width:0; }
.team-app .invitation-meta small { margin:0; flex:none; font-size:14px; }
.invitation-meta strong { overflow-wrap:anywhere; font-size:15px; }
.team-app .invitation-card { gap:22px; }
@media(min-width:900px) {
  .team-app .invitation-card:has(.invite-decision) { grid-template-columns:minmax(0,1fr) auto; align-items:center; }
  .invitation-card:has(.invite-decision) > :not(.invite-decision) { grid-column:1/-1; }
  .invitation-card:has(.invite-decision) > .section-heading { grid-column:1; grid-row:1; justify-content:flex-start; flex-wrap:wrap; }
  .team-app .invitation-card .invite-decision { grid-row:1; grid-column:2; }
}
.draft-saved { display:inline-flex; gap:7px; align-items:center; margin-right:auto; color:#17654f; font-size:14px; line-height:1.6; font-weight:600; }
.draft-saved:empty { display:none; }
.team-app .draft-steps > .posting-preview { display:grid; gap:22px; scroll-margin-top:90px; overflow-wrap:anywhere; border-top:1px solid var(--border); }
.posting-preview:focus { outline:none; }
.posting-preview .preview-heading { display:grid; gap:8px; }
.posting-preview .preview-heading h2 { font-size:14px; font-weight:600; color:var(--muted); }
.posting-preview .preview-heading h3 { font-size:clamp(21px,2.2vw,28px); line-height:1.4; letter-spacing:-.035em; word-break:keep-all; }
.preview-facts { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:10px; margin:0; }
.preview-facts > div,.preview-brief { background:var(--soft); border-radius:10px; padding:16px 18px; }
.preview-facts dt { font-size:14px; color:var(--muted); }
.preview-facts dd { font-size:17px; font-weight:700; margin:5px 0 0; }
.posting-preview p { margin:0; white-space:pre-line; line-height:1.75; word-break:keep-all; }
.preview-brief h3,.preview-work h3 { font-size:18px; line-height:1.5; }
.preview-brief h3 { margin:0 0 8px; }
.preview-work,.preview-work article,.preview-empty,.unlinked { display:grid; gap:12px; min-width:0; }
.preview-work article,.preview-empty { padding:18px; border:1px solid var(--border); border-radius:12px; }
.preview-empty { gap:16px; }
.preview-actions,.preview-row { display:flex; align-items:center; flex-wrap:wrap; gap:10px; }
.preview-row { justify-content:space-between; }
.preview-work article p,.preview-empty p { color:var(--muted); }
.preview-work article button,.preview-next { justify-self:end; }
.unlinked-row { display:grid; justify-items:start; gap:8px; overflow-wrap:anywhere; }
.unlinked { padding:16px; background:#fff6e6; color:#603810; border-radius:10px; }
@media(max-width:640px) {
  .draft-saved { flex-basis:100%; }
  .team-app .draft-steps > .posting-preview { gap:16px; }
  .preview-facts > div,.preview-brief,.preview-empty,.preview-work article { padding:13px; }
  .preview-facts dd { font-size:15px; }
  .preview-actions button,.preview-next { width:100%; }
}
</style>

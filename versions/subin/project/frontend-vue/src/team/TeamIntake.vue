<script setup lang="ts">
import RequestText from './RequestText.vue'
import { ChevronDown, ChevronUp, FilePenLine, Mail, Plus, Sparkles } from 'lucide-vue-next'
import DocumentPanel from './DocumentPanel.vue'
import InvitationRequirements from './InvitationRequirements.vue'
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import { onBeforeRouteLeave, onBeforeRouteUpdate, useRoute, useRouter } from 'vue-router'
import { ApiError } from './change-api'
import { useAuthStore } from './auth-store'
import { canStartTrade } from './access'
import { publish } from './recruitment'
import { decideInvitation, getDraft, getInvitation, invite, listDrafts, listInvitations, saveDraft } from './intake-api'
import type { DraftInput, IntakeDraft, Invitation, RequestItem } from './intake-api'

import CompletionDate from './CompletionDate.vue'
import ConsultPanel from './ConsultPanel.vue'
import { commercialTerm } from './consultation-items'
const consulting = ref(false)
const pendingAnswers = ref(false)
const opened = ref(0)
const blankItem = (): RequestItem => ({
  itemId: null, itemKey: null, title: '', text: '', kind: 'FEATURE', audience: 'COMMON', state: 'KNOWN',
})
const blankDraft = (): DraftInput => ({
  title: '', brief: '', items: [], budgetMode: 'NEGOTIABLE', budgetAmountWon: null,
  deadlineMode: 'NEGOTIABLE', desiredCompletionDate: null,
})
const auth = useAuthStore()
const member = computed(() => auth.member)
const drafts = ref<Awaited<ReturnType<typeof listDrafts>>['items']>([])
const previewCount = 3
const showAllDrafts = ref(false)
const visibleDrafts = computed(() => showAllDrafts.value ? drafts.value : drafts.value.slice(0, previewCount))
const draftCursor = ref<string | null>(null)
const invitations = ref<Invitation[]>([])
const invitationCursor = ref<string | null>(null)
const canWrite = computed(() => canStartTrade(member.value))
const route = useRoute()
const router = useRouter()
function routeId(value: unknown) {
  return typeof value === 'string' && /^[1-9][0-9]{0,18}$/.test(value) ? value : undefined
}
const requestDeveloper = routeId(route.query.requestDeveloper)
const directoryQuery = typeof route.query.q === 'string' ? route.query.q.slice(0, 100) : undefined
const invitationId = routeId(route.query.invitation)
const inInbox = Boolean(invitationId || route.query.box || route.query.section === 'invitations')
const linkedInvitation = ref<HTMLElement>()
const draftTitle = ref<InstanceType<typeof RequestText>>()
const box = ref<'RECEIVED' | 'SENT'>(route.query.box === 'sent' ? 'SENT' : 'RECEIVED')
const publishMode = ref<'public' | 'direct'>('public')
const draft = ref<IntakeDraft | null>(null)
const editing = ref(false)
const form = ref(blankDraft())
const invitee = ref('')
const busy = ref(false)
const error = ref('')
const message = ref('')
const stale = ref(false)
let pending: { signature: string; key: string } | undefined

const dirty = computed(() => draft.value && JSON.stringify(inputFor(draft.value)) !== JSON.stringify(form.value))
const unsaved = computed(() => pendingAnswers.value || dirty.value ||
  (editing.value && !draft.value && JSON.stringify(form.value) !== JSON.stringify(blankDraft())))
function confirmLeaving() {
  return !unsaved.value || window.confirm('저장하지 않은 의뢰 내용이나 상담 답변이 있어요. 저장하지 않고 이동할까요?')
}
function beforeUnload(event: BeforeUnloadEvent) {
  if (unsaved.value) { event.preventDefault(); event.returnValue = true }
}
onMounted(() => window.addEventListener('beforeunload', beforeUnload))
onUnmounted(() => window.removeEventListener('beforeunload', beforeUnload))
onBeforeRouteLeave(to => !auth.member || to.name === 'login' || confirmLeaving())
onBeforeRouteUpdate(() => confirmLeaving())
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
  message.value = error.value = ''
  try { await operation() }
  catch (cause) {
    const code = cause instanceof ApiError ? cause.code : ''
    stale.value ||= ['STALE_REVISION', 'IDEMPOTENCY_EXPIRED'].includes(code)
    error.value = ({
      RESOURCE_NOT_FOUND: invitationId ? '해당 초대를 열 수 없어요. 초대함을 확인해 주세요.' : '해당 내용을 찾을 수 없어요. 목록을 다시 확인해 주세요.',
      STALE_REVISION: '다른 곳에서 내용이 바뀌었어요. 저장한 내용을 다시 열어 확인해 주세요.',
      STATE_CONFLICT: '현재 상태에서 처리할 수 없어요. 진행 중인 초대나 저장된 초안을 확인해 주세요.',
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
  const page = await listInvitations(box.value, append ? invitationCursor.value ?? undefined : undefined)
  invitations.value = append ? [...invitations.value, ...page.items] : page.items
  invitationCursor.value = page.nextCursor
}
onMounted(async () => {
  await run(async () => {
    if (invitationId) {
      const row = await getInvitation(invitationId)
      const participant = box.value === 'SENT' ? row.senderId : row.recipientId
      if (participant !== member.value?.memberId) throw new ApiError(404, 'RESOURCE_NOT_FOUND')
      invitations.value = [row]
    } else if (inInbox) await loadInvitations()
    else await Promise.all([loadDrafts(), loadInvitations()])
  })
  if (route.query.draft === 'new' && !inInbox && canWrite.value) newDraft()
  if (inInbox) {
    await nextTick()
    linkedInvitation.value?.focus()
  }
})
function focusConsult() {
  const target = document.getElementById('draft-consultation')
  target?.focus({ preventScroll: true })
  target?.scrollIntoView({ block: 'start' })
}
function newDraft() {
  if (!canWrite.value || !confirmLeaving()) return
  pendingAnswers.value = false
  message.value = error.value = ''
  deadline.value = invitee.value = ''
  editing.value = true
  draft.value = null
  form.value = blankDraft()
  stale.value = false
  publishMode.value = 'public'
  void nextTick(() => draftTitle.value?.focus())
}
function editDraft(id: string, action?: 'answer' | 'apply') {
  if (!action && !confirmLeaving()) return
  return run(async () => {
    const updated = await getDraft(id)
    if (draft.value?.draftId !== id) deadline.value = invitee.value = ''
    draft.value = updated
    pendingAnswers.value = false
    opened.value++
    form.value = inputFor(draft.value)
    editing.value = true
    stale.value = false
    if (!action) {
      publishMode.value = 'public'
      await nextTick()
      draftTitle.value?.focus()
    } else {
      message.value = action === 'answer' ? '답변을 저장했어요. 다시 상담하면 새 답변도 참고해요.' : '선택한 항목을 의뢰 초안에 저장했어요.'
      await nextTick()
      if (action === 'answer') focusConsult()
      else document.getElementById('draft-status')?.focus()
    }
  })
}
function save() {
  if (!canWrite.value || stale.value || pendingAnswers.value || (draft.value && !dirty.value)) return
  const input = {
    ...form.value, title: form.value.title.trim(), brief: form.value.brief.trim(),
    items: form.value.items.map(item => ({ ...item, title: item.title.trim(), text: item.text.trim() })),
    budgetAmountWon: form.value.budgetMode === 'AMOUNT' ? form.value.budgetAmountWon : null,
    desiredCompletionDate: form.value.deadlineMode === 'DATE' ? form.value.desiredCompletionDate : null,
  }
  const incomplete = input.items.findIndex(item => !item.title || (item.state === 'KNOWN' && !item.text))
  if (!input.title || !input.brief || incomplete !== -1) {
    error.value = !input.title ? '의뢰 제목을 입력해 주세요.' : !input.brief ? '의뢰 내용을 입력해 주세요.'
      : '의뢰 항목 ' + (incomplete + 1) + (input.items[incomplete].title ? '의 내용을 입력해 주세요.' : '의 이름을 입력해 주세요.')
    return
  }
  return run(async () => {
    draft.value = await saveDraft(draft.value, input, key('draft', [draft.value?.draftId, draft.value?.rowVersion, input]))
    form.value = inputFor(draft.value)
    pending = undefined
    await loadDrafts()
    message.value = '의뢰 초안을 저장했어요.'
  })
}
const deadline = ref('')
const confirmed = ref(false)
const hasPublicFeature = computed(() => draft.value?.items.some(item => item.kind === 'FEATURE' && item.state !== 'EXCLUDED'))
watch([draft, dirty, deadline], () => { confirmed.value = false })
function publishDraft() {
  const selected = draft.value
  if (!canWrite.value || pendingAnswers.value || !selected?.editable || dirty.value || stale.value || !confirmed.value) return
  if (!(Date.parse(deadline.value) > Date.now())) {
    error.value = '모집 마감은 현재 시각 이후로 정해 주세요.'
    return
  }
  return run(async () => {
    const posting = await publish(selected, deadline.value, key('publish', [selected.draftId, selected.rowVersion, deadline.value]))
    draft.value = { ...selected, editable: false }
    if (requestDeveloper) {
      await router.push({ name: 'developer-portfolio', params: { memberId: requestDeveloper },
        query: { from: 'directory', q: directoryQuery, request: 'yes', requestPosting: posting.postingId } })
      return
    }
    message.value = '공고를 등록했어요. ‘내 공고’에서 지원자를 확인해 주세요.'
    await loadDrafts()
  })
}
function sendInvite() {
  const selected = draft.value
  const loginId = invitee.value.trim()
  if (!canWrite.value || pendingAnswers.value || !selected?.editable || dirty.value || stale.value || !loginId) return
  return run(async () => {
    await invite(selected, loginId, key('invite', [selected.draftId, selected.rowVersion, loginId]))
    pending = undefined
    invitee.value = ''
    box.value = 'SENT'
    await loadInvitations()
    message.value = '선택한 초안으로 개발자에게 초대를 보냈어요.'
  })
}
function decide(row: Invitation, action: 'accept' | 'decline' | 'cancel') {
  if (action === 'accept' && !canWrite.value) return
  return run(async () => {
    const updated = await decideInvitation(row, action, key(action, [row.invitationId, row.snapshotHash]))
    invitations.value = invitations.value.map(item => item.invitationId === updated.invitationId ? updated : item)
    pending = undefined
    message.value = updated.workspaceId ? '초대를 수락했어요. 이제 계약을 협의할 수 있어요.'
      : action === 'cancel' ? '보낸 초대를 취소했어요.' : action === 'decline' ? '초대를 거절했어요.' : '초대를 수락했어요.'
  })
}
</script>

<template>
  <div class="account-page intake-page">
    <div class="page-head"><div><h1>{{ inInbox ? (box === 'SENT' ? '보낸 초대' : '받은 초대') : '의뢰와 초대' }}</h1>
      <RouterLink v-if="inInbox" class="text-link" :to="{ name: 'intake' }">의뢰 초안으로 돌아가기</RouterLink>
      <p v-else class="muted">필요한 기능을 정리한 뒤 공개 모집을 시작하거나 개발자를 직접 초대하세요.</p></div></div>
    <p v-if="error" class="account-error" role="alert">{{ error }}</p>
    <p v-if="message" id="draft-status" tabindex="-1" role="status">{{ message }}</p>
    <p v-if="!canWrite" class="muted">현재 계정으로는 새 의뢰 작성과 초대 수락이 제한됩니다.</p>
    <div class="intake-work" :class="{ inbox: inInbox }">
    <section v-if="!inInbox" class="account-panel draft-editor">
      <div class="intake-title"><h2><FilePenLine :size="20" aria-hidden="true"/>의뢰 초안</h2>
      <button class="button primary" v-if="canWrite" type="button" :disabled="busy || consulting" @click="newDraft"><Plus :size="16" aria-hidden="true"/>새 의뢰 작성</button></div>
      <p v-if="canWrite && !editing && !drafts.length && !busy">아직 작성한 의뢰가 없어요. 새 의뢰를 작성하고 초안을 저장하세요.</p>
      <button v-if="drafts.length > previewCount" class="draft-toggle text-link" type="button"
              :aria-expanded="showAllDrafts" aria-controls="saved-drafts" @click="showAllDrafts = !showAllDrafts">
        <component :is="showAllDrafts ? ChevronUp : ChevronDown" :size="18" aria-hidden="true"/>
        {{ showAllDrafts ? '초안 목록 접기' : '저장한 초안 ' + (drafts.length - previewCount) + '개 더 보기' }}
      </button>
      <ul v-if="drafts.length" id="saved-drafts" class="saved-drafts" aria-label="저장된 의뢰 초안">
        <li v-for="item in visibleDrafts" :key="item.draftId">
          <button class="button" type="button" :disabled="busy || consulting" @click="editDraft(item.draftId)">{{ item.title || '제목 없는 초안' }} 열기</button>
        </li>
      </ul>
      <button v-if="draftCursor && (showAllDrafts || drafts.length <= previewCount)" class="button" type="button" :disabled="busy" @click="showAllDrafts = true; run(() => loadDrafts(true))">초안 더 보기</button>
      <p v-if="editing && !form.items.length && draft?.editable && !dirty">‘AI 상담으로 이동’을 눌러 기능을 추천받거나 ‘의뢰 항목 추가’로 직접 작성해 주세요.</p>
      <button v-if="canWrite && editing && draft?.editable && !dirty && !stale" type="button" class="consult-shortcut" @click="focusConsult"><Sparkles :size="16" aria-hidden="true"/>AI 상담으로 이동</button>
      <form v-if="editing" class="draft-body" @submit.prevent="save">
        <fieldset :disabled="!canWrite || busy || consulting || pendingAnswers || stale || draft?.editable === false">
          <p v-if="!draft" class="muted">제목과 의뢰 내용을 저장하면 AI 상담을 시작할 수 있어요. 예산과 희망 완료일은 나중에 정해도 돼요.</p>
          <RequestText label="의뢰 제목" ref="draftTitle" placeholder="예) 레스토랑 메뉴와 예약 웹사이트" v-model="form.title" required :limit="160" />
          <RequestText label="의뢰 내용" v-model="form.brief" placeholder="예를 들어 손님이 메뉴를 보고 테이블을 예약하면, 제가 예약을 승인하고 싶어요. 결제는 매장에서만 해요." required :limit="4000" :rows="3" />
          <label>예산 방식<select v-model="form.budgetMode"><option value="NEGOTIABLE">협의</option><option value="AMOUNT">금액 입력</option></select></label>
          <label v-if="form.budgetMode === 'AMOUNT'">예산 (원)<input v-model.number="form.budgetAmountWon" type="number" min="1" max="999999999999999" required></label>
          <label>희망 납기<select v-model="form.deadlineMode"><option value="NEGOTIABLE">협의</option><option value="DATE">날짜 입력</option></select></label>
          <CompletionDate v-if="form.deadlineMode === 'DATE'" :key="opened" v-model="form.desiredCompletionDate" label="희망 완료일" required />
          <fieldset v-for="(item,index) in form.items" :key="index">
            <legend>의뢰 항목 {{ index + 1 }}</legend>
            <small v-if="commercialTerm(item.itemKey)">{{ item.itemKey === 'budget' ? '희망 예산은 위의 ‘예산 방식’에서 금액을 직접 입력할 수 있어요.' : '희망 개발 기간과 별개로 위의 ‘희망 납기’에서 완료일을 정할 수 있어요.' }}</small>
            <RequestText label="항목 이름" placeholder="예) 날짜와 시간 선택" v-model="item.title" required :limit="160" />
            <label>항목 종류<select v-model="item.kind"><option value="FEATURE">기능</option><option value="CONDITION">조건</option></select></label>
            <label v-if="!commercialTerm(item.itemKey)">이용 대상<select v-model="item.audience"><option value="COMMON">공통</option><option value="CUSTOMER">고객</option><option value="OWNER">운영자</option></select></label>
            <label>범위 상태<select v-model="item.state"><option value="KNOWN">{{ commercialTerm(item.itemKey) ? '희망 조건' : '정해짐' }}</option><option value="UNDECIDED">미정</option><option value="EXCLUDED">제외</option></select></label>
            <RequestText label="항목 내용" :placeholder="item.kind === 'FEATURE' ? '어떤 기능이 어떻게 동작하면 좋을지 적어 주세요.' : '예산이나 일정처럼 지켜야 할 조건을 적어 주세요.'" v-model="item.text" :required="item.state === 'KNOWN'" :limit="2000" :rows="2" auto-grow />
            <button v-if="form.items.length > 0" class="button" type="button" @click="form.items.splice(index, 1)">이 항목 제거</button>
          </fieldset>
          <small v-if="form.items.length >= 50">의뢰 항목은 50개까지 저장할 수 있어요. 기존 항목을 합치거나 지운 뒤 추가해 주세요.</small>
          <button class="button" type="button" :disabled="form.items.length >= 50" @click="form.items.push(blankItem())">의뢰 항목 추가</button>
          <button class="button primary" type="submit" :disabled="!!draft && !dirty">의뢰 초안 저장</button>
        </fieldset>
      </form>
      <DocumentPanel v-if="editing && draft" :key="draft.draftId" scope="draft" :target-id="draft.draftId"
        :upload-disabled="!canWrite || !draft.editable" />
      <p v-if="pendingAnswers">상담 답변을 저장하거나 입력을 지우면 초안을 다시 편집할 수 있어요.</p>
      <p v-if="dirty && draft?.consultationAnswers?.length">의뢰 내용을 직접 수정해 저장하면 기존 상담 답변이 초기화돼요.</p>
      <div v-if="canWrite && editing && draft?.editable && draft.items.length" class="publish-controls">
        <h2>개발자 모집</h2>
        <p v-if="dirty" class="muted">수정 내용을 저장한 다음 모집할 수 있어요.</p>
        <p v-else-if="requestDeveloper" class="muted">공고 등록 후 선택한 개발자에게 지원 요청을 보낼 수 있어요.</p>
        <div class="actions" role="group" aria-label="모집 방식">
          <button type="button" :aria-pressed="publishMode === 'public'" @click="publishMode = 'public'">공고 올리기</button>
          <button type="button" :aria-pressed="publishMode === 'direct'" @click="publishMode = 'direct'">개발자 직접 초대</button>
        </div>
      </div>
      <form v-if="canWrite && editing && draft?.editable && draft.items.length && publishMode === 'public'" @submit.prevent="publishDraft">
        <fieldset :disabled="busy || consulting || pendingAnswers || !!dirty || stale">
          <legend>공개 모집</legend>
          <p v-if="!dirty && !hasPublicFeature" class="muted">공고를 등록하려면 ‘의뢰 항목 추가’에서 기능을 하나 이상 저장해 주세요. ‘제외’로 표시한 기능은 모집 대상에 들어가지 않아요.</p>
          <label>모집 마감 (현지 시각)<input v-model="deadline" type="datetime-local" required></label>
          <small>개발자의 지원을 언제까지 받을지 정해 주세요. 희망 완료일은 작업을 마치고 싶은 날짜예요.</small>
          <label><input v-model="confirmed" type="checkbox" required> 닉네임과 저장한 의뢰 내용, 예산, 희망 완료일을 공개합니다. 연락처 등 개인 정보가 없는지 확인했어요.</label>
          <button class="button primary" :disabled="!confirmed || !hasPublicFeature">공고 등록</button>
        </fieldset>
      </form>
      <RouterLink class="text-link" :to="{ name: 'recruitment' }">공개 모집과 내 공고 보기</RouterLink>
      <p v-if="draft && !draft.editable">초대가 수락됐거나 공고에 연결된 의뢰 초안이에요.</p>
      <form v-if="canWrite && editing && draft?.editable && draft.items.length && publishMode === 'direct'" @submit.prevent="sendInvite">
        <fieldset :disabled="busy || consulting || pendingAnswers || !!dirty || stale">
          <legend>개발자 직접 초대</legend>
          <label>개발자 로그인 아이디<input v-model="invitee" required maxlength="100" autocomplete="off"></label>
          <small>개발자가 로그인할 때 쓰는 아이디를 입력해 주세요. 상대가 초대를 수락하면 계약 협의를 시작할 수 있어요.</small>
          <button class="button primary" type="submit">저장한 초안으로 초대</button>
        </fieldset>
        <p v-if="dirty">변경 내용을 저장한 뒤 초대할 수 있어요.</p>
      </form>
    </section>
    <aside class="intake-side" aria-label="상담과 초대함">
      <template v-if="!inInbox && canWrite">
      <ConsultPanel id="draft-consultation" tabindex="-1" v-if="canWrite && editing && draft?.editable && !dirty && !stale" :key="opened + ':' + draft.draftId + ':' + draft.rowVersion"
        :draft="draft" @working="consulting = $event" @pending="pendingAnswers = $event" @updated="editDraft" />
      <div v-else-if="!draft || (draft.editable && !stale)" class="account-panel consult-prompt">
        <h2><Sparkles :size="20" aria-hidden="true"/>AI 의뢰 상담</h2>
        <p>{{ dirty ? '바뀐 내용을 저장하면 새 조건으로 상담할 수 있어요.' : '먼저 의뢰 초안을 저장하세요. AI가 제안한 항목 중 필요한 것만 골라 반영할 수 있어요.' }}</p>
      </div>
      </template>
    <section ref="linkedInvitation" tabindex="-1" class="account-panel" aria-labelledby="invitations-title">
      <h2 id="invitations-title"><Mail :size="20" aria-hidden="true"/>초대</h2>
      <p v-if="member">나를 직접 초대할 때 쓰는 아이디 <strong>{{ member.loginId }}</strong></p>
      <RouterLink v-if="invitationId" :to="{ name: 'intake', query: { box: box === 'SENT' ? 'sent' : 'received' } }" class="text-link">전체 초대 보기</RouterLink>
      <label v-else>초대함<select v-model="box" :disabled="busy" @change="run(() => loadInvitations())">
        <option value="RECEIVED">받은 초대</option><option value="SENT">보낸 초대</option>
      </select></label>
      <p v-if="!busy && !error && !invitations.length">표시할 초대가 없어요.</p>
      <article v-for="row in invitations" :key="row.invitationId">
        <h3>{{ row.draftSnapshot.title }}</h3>
        <div class="section-heading">
          <span class="badge" :data-state="row.status">{{ states[row.status] ?? '상태 확인 필요' }}</span>
          <p class="muted">응답 기한 {{ new Date(row.expiresAt).toLocaleString('ko-KR', { timeZone: 'Asia/Seoul' }) }} (한국 시간)</p>
        </div>
        <p class="muted">초대자 {{ row.senderNickname ?? '#' + row.senderId }} ({{ row.senderSide === 'DEVELOPER' ? '개발자' : '의뢰인' }}) · {{ row.entryMode === 'REGISTER_EXISTING' ? '기존 계약 등록' : '새 계약 협의' }}</p>
        <template v-if="(row.senderId === auth.member?.memberId || row.status === 'ACCEPTED') && row.draftSnapshot.items">
          <p class="preserve">{{ row.draftSnapshot.brief }}</p>
          <InvitationRequirements :items="row.draftSnapshot.items" />
        </template>
        <p v-else class="muted">의뢰 상세 내용은 초대를 수락한 뒤 확인할 수 있어요.</p>
        <RouterLink v-if="row.workspaceId" :to="{ name: 'initial-contract', params: { id: row.invitationId }, query: { workspace: row.workspaceId } }">계약 협의 열기</RouterLink>
        <template v-else-if="row.status === 'PENDING' && row.basisCurrent">
          <div v-if="box === 'RECEIVED'" class="actions">
            <button v-if="canWrite" class="button primary" type="button" :disabled="busy" @click="decide(row, 'accept')">초대 수락하고 계약 협의 시작</button>
            <button class="button" type="button" :disabled="busy" @click="decide(row, 'decline')">초대 거절</button>
          </div>
          <button v-else class="button" type="button" :disabled="busy" @click="decide(row, 'cancel')">초대 취소</button>
        </template>
      </article>
      <button v-if="invitationCursor" class="button" type="button" :disabled="busy" @click="run(() => loadInvitations(true))">초대 더 보기</button>
    </section>
    </aside>
    </div>
  </div>
</template>

<style scoped>
.intake-page { width: min(740px, calc(100% - 2rem)); overflow-wrap: anywhere; }
.account-panel { grid-template-columns: minmax(0, 1fr); }
.account-panel .button { max-width: 100%; white-space: normal; }
h2, h3, p, ul { margin: 0; }
fieldset, article { display: grid; gap: .6rem; min-width: 0; }
fieldset { border: 1px solid var(--border); border-radius: .45rem; }
article { border-top: 1px solid var(--border); padding-top: .75rem; }
input, select, textarea { font: inherit; }
select, textarea { width: 100%; padding: .55rem; border: 1px solid var(--border); border-radius: .4rem; }
.actions { display: flex; flex-wrap: wrap; gap: .5rem; }
.intake-work { display:grid; grid-template-columns: minmax(0,1.28fr) minmax(0,1fr); gap:18px; align-items:start; }
.intake-work.inbox { grid-template-columns: minmax(0, 1fr); max-width: 760px; margin-inline: auto; }
.intake-title, h2 { display:flex; align-items:center; gap:9px; }
.intake-title { justify-content:space-between; flex-wrap:wrap; }
h2 svg { color:var(--blue); }
.intake-side { display:grid; gap:18px; }
.intake-side .account-panel { margin:0; }
.intake-side .consult-prompt { background:#eff4ff; border-color:#d5e2fe; color:var(--reading); }
.draft-toggle { display:inline-flex; align-items:center; justify-self:start; border:none; background:none; padding-inline:0; }
.saved-drafts { display:grid; grid-template-columns:minmax(0,1fr); gap:8px; padding:0; margin:0; list-style:none; }
.saved-drafts .button { width:100%; justify-content:flex-start; text-align:left; }
.draft-body > fieldset { padding:0; border:none; margin:0; gap:15px; }
.draft-body fieldset fieldset { padding:14px; background:var(--soft); border-radius:10px; }
.draft-body legend { padding:0 5px; color:var(--blue-dark); font-weight:650; }
.intake-work form:not(.draft-body) fieldset { padding:16px; gap:12px; }
.intake-page .consult-shortcut { display:none; }
@media (max-width: 880px) {
  .intake-page .consult-shortcut { display:inline-flex; color:var(--blue-dark); background:var(--blue-light); border-color:#ceddf9; }
  #draft-consultation { scroll-margin-top:16px; }
  .intake-work { display:flex; flex-direction:column; gap:0; }
  .intake-work > * { width:100%; }
  .intake-work .intake-side { display:contents; }
  .intake-side > * { margin-bottom:18px !important; }
}
</style>

<script setup lang="ts">
import DocumentPanel from './DocumentPanel.vue'
import InvitationRequirements from './InvitationRequirements.vue'
import { ArrowRight, FilePlus2, Plus } from 'lucide-vue-next'
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ApiError } from './change-api'
import { useAuthStore } from './auth-store'
import { canStartTrade } from './access'
import { publish } from './recruitment'
import { decideInvitation, getDraft, getInvitation, invite, listDrafts, listInvitations, saveDraft } from './intake-api'
import type { DraftInput, IntakeDraft, Invitation, RequestItem } from './intake-api'

import ConsultPanel from './ConsultPanel.vue'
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
const publishMode = ref<'public' | 'direct' | null>(null)
const box = route.query.box === 'sent' ? 'SENT' : 'RECEIVED'
const inboxTitle = box === 'SENT' ? '보낸 초대' : '받은 초대'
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
const hasRecruitableFeature = computed(() => draft.value?.items.some(item =>
  item.kind === 'FEATURE' && item.state !== 'EXCLUDED') ?? false)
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
      RESOURCE_NOT_FOUND: '해당 초대를 열 수 없어요. 초대함을 확인해 주세요.',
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
  if (route.query.draft === 'new' && !inInbox && canWrite.value) newDraft()
  if (invitationId && invitations.value.length) {
    await nextTick()
    linkedInvitation.value?.focus()
  }
})
function newDraft() {
  inviteSent.value = false
  publishedPostingId.value = null
  editing.value = true
  draft.value = null
  form.value = blankDraft()
  stale.value = false
  publishMode.value = null
  void nextTick(() => draftTitle.value?.focus())
}
function editDraft(id: string) {
  return run(async () => {
    draft.value = await getDraft(id)
    inviteSent.value = false
    publishedPostingId.value = null
    form.value = inputFor(draft.value)
    editing.value = true
    stale.value = false
    publishMode.value = null
    await nextTick()
    draftTitle.value?.focus()
  })
}
function save() {
  if (stale.value || !canWrite.value) return
  const input = {
    ...form.value, title: form.value.title.trim(), brief: form.value.brief.trim(),
    items: form.value.items.map(item => ({ ...item, title: item.title.trim(), text: item.text.trim() })),
    budgetAmountWon: form.value.budgetMode === 'AMOUNT' ? form.value.budgetAmountWon : null,
    desiredCompletionDate: form.value.deadlineMode === 'DATE' ? form.value.desiredCompletionDate : null,
  }
  if (!input.title || !input.brief || input.items.some(item => !item.title || (item.state === 'KNOWN' && !item.text))) {
    error.value = '의뢰 제목과 내용, 각 항목의 이름과 정해진 내용을 작성해 주세요.'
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
watch([draft, dirty, deadline], () => { confirmed.value = false })
function publishDraft() {
  const selected = draft.value
  if (!selected?.editable || dirty.value || stale.value || !confirmed.value || !hasRecruitableFeature.value) return
  if (!(Date.parse(deadline.value) > Date.now())) {
    error.value = '모집 마감은 현재 시각 이후로 정해 주세요.'
    return
  }
  return run(async () => {
    const posting = await publish(selected, deadline.value, key('publish', [selected.draftId, selected.rowVersion, deadline.value]))
    draft.value = { ...selected, editable: false }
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
  const selected = draft.value
  const loginId = invitee.value.trim()
  if (!selected?.editable || dirty.value || stale.value || !loginId) return
  return run(async () => {
    await invite(selected, loginId, key('invite', [selected.draftId, selected.rowVersion, loginId]))
    pending = undefined
    invitee.value = ''
    inviteSent.value = true
    message.value = '선택한 초안으로 개발자에게 초대를 보냈어요.'
  })
}
function decide(row: Invitation, action: 'accept' | 'decline' | 'cancel') {
  if (action === 'accept' && !canWrite.value) return
  return run(async () => {
    const updated = await decideInvitation(row, action, key(action, [row.invitationId, row.snapshotHash]))
    invitations.value = invitations.value.map(item => item.invitationId === updated.invitationId ? updated : item)
    pending = undefined
    message.value = updated.workspaceId ? '초대를 수락했어요. 이제 계약을 협의할 수 있어요.' : '초대 상태를 기록했어요.'
  })
}
</script>

<template>
  <div class="intake-page">
    <header class="page-head">
      <h1>{{ inInbox ? inboxTitle : '의뢰 초안' }}</h1>
      <button v-if="!inInbox && !editing && canWrite" class="primary" type="button" :disabled="busy || consulting" @click="newDraft">
        <Plus :size="17" aria-hidden="true" /> 새 의뢰 작성
      </button>
    </header>
    <p v-if="error" class="error" role="alert">{{ error }}</p>
    <p v-if="message" class="message" role="status">{{ message }}</p>
    <RouterLink v-if="inviteSent" :to="{ name: 'intake', query: { box: 'sent' } }" class="button-link sent-link">보낸 초대 확인</RouterLink>
    <section v-if="!inInbox">
      <template v-if="!editing">
        <div v-if="!busy && !error && !drafts.length" class="panel empty">
          <FilePlus2 :size="28" aria-hidden="true" /><h2>저장한 의뢰 초안이 없어요</h2>
        </div>
        <ul v-if="drafts.length" class="draft-list">
          <li v-for="item in drafts" :key="item.draftId">
            <button type="button" :disabled="busy || consulting" @click="editDraft(item.draftId)">
              {{ item.title || '제목 없는 초안' }} <ArrowRight :size="16" aria-hidden="true" />
            </button>
          </li>
        </ul>
        <button v-if="draftCursor" type="button" :disabled="busy" @click="run(() => loadDrafts(true))">초안 더 보기</button>
      </template>
      <div v-else class="account-panel">
        <header class="section-heading">
          <h2>{{ draft ? '의뢰 내용' : '새 의뢰 작성' }}</h2>
          <button type="button" :disabled="busy || consulting" @click="editing = false">초안 목록</button>
        </header>
        <form @submit.prevent="save">
          <fieldset :disabled="busy || consulting || stale || !canWrite || draft?.editable === false">
            <p class="muted">제목과 의뢰 내용은 필수예요. 예산과 희망 납기는 협의할 수 있으며, 공개 모집에는 기능 항목이 하나 이상 필요해요.</p>
            <label>의뢰 제목<input placeholder="예: 공방 수업 예약 페이지 제작" ref="draftTitle" v-model="form.title" required maxlength="160"></label>
            <label>의뢰 내용<textarea placeholder="어떤 일을 맡기고 싶은지, 누가 사용할지 적어 주세요." v-model="form.brief" required maxlength="4000" rows="3"></textarea></label>
            <div class="form-grid">
              <label>예산 방식<select v-model="form.budgetMode"><option value="NEGOTIABLE">협의</option><option value="AMOUNT">금액 입력</option></select></label>
              <label v-if="form.budgetMode === 'AMOUNT'">예산 (원)<input v-model.number="form.budgetAmountWon" type="number" min="1" max="999999999999999" required></label>
              <label>희망 납기<select v-model="form.deadlineMode"><option value="NEGOTIABLE">협의</option><option value="DATE">날짜 입력</option></select></label>
              <label v-if="form.deadlineMode === 'DATE'">희망 완료일<input v-model="form.desiredCompletionDate" type="date" required></label>
            </div>
            <fieldset v-for="(item,index) in form.items" :key="index">
              <legend>의뢰 항목 {{ index + 1 }}</legend>
              <label>항목 이름<input placeholder="예: 날짜 및 시간 선택" v-model="item.title" required maxlength="160"></label>
              <div class="form-grid">
                <label>항목 종류<select v-model="item.kind"><option value="FEATURE">기능</option><option value="CONDITION">조건</option></select></label>
                <label>이용 대상<select v-model="item.audience"><option value="COMMON">공통</option><option value="CUSTOMER">고객</option><option value="OWNER">운영자</option></select></label>
                <label>범위 상태<select v-model="item.state"><option value="KNOWN">정해짐</option><option value="UNDECIDED">미정</option><option value="EXCLUDED">제외</option></select></label>
              </div>
              <label>항목 내용<textarea placeholder="이 기능이 어떻게 동작하면 좋을지 작성해 주세요." v-model="item.text" :required="item.state === 'KNOWN'" maxlength="2000" rows="2"></textarea></label>
              <button v-if="form.items.length > 0" class="button" type="button" @click="form.items.splice(index, 1)">이 항목 제거</button>
            </fieldset>
            <div v-if="draft?.editable !== false" class="actions">
              <button class="button" type="button" :disabled="form.items.length >= 50" @click="form.items.push(blankItem())">의뢰 항목 추가</button>
              <button class="button primary" type="submit">의뢰 초안 저장</button>
            </div>
          </fieldset>
        </form>
        <DocumentPanel v-if="editing && draft" :key="draft.draftId" scope="draft" :target-id="draft.draftId"
          :upload-disabled="!draft.editable" />
        <ConsultPanel v-if="editing && draft?.editable && !dirty && !stale && canWrite" :key="draft.draftId + ':' + draft.rowVersion"
          :draft="draft" @working="consulting = $event" @updated="editDraft" />
        <p v-if="dirty && draft?.consultationAnswers?.length">의뢰 내용을 직접 수정해 저장하면 기존 상담 답변이 초기화돼요.</p>
        <div v-if="canWrite && draft?.editable" class="publish-controls">
          <h2>개발자 모집</h2>
          <p v-if="dirty" class="muted">수정 내용을 저장하면 모집할 수 있어요.</p>
          <p v-else-if="!hasRecruitableFeature" class="muted">공고를 올리려면 정해짐 또는 미정 상태의 기능을 하나 이상 저장해 주세요.</p>
          <p v-else-if="requestDeveloper" class="muted">공고를 등록하면 선택한 개발자에게 지원 요청을 보낼 수 있어요.</p>
          <div class="actions" role="group" aria-label="모집 방식">
            <button type="button" :aria-pressed="publishMode === 'public' && hasRecruitableFeature" :disabled="!!dirty || busy || consulting || stale || !hasRecruitableFeature"
              @click="publishMode = 'public'">공고 올리기</button>
            <button type="button" :aria-pressed="publishMode === 'direct' && draft.items.length > 0" :disabled="!!dirty || busy || consulting || stale || !draft.items.length"
              @click="publishMode = 'direct'">개발자 직접 초대</button>
          </div>
        </div>
        <form v-if="canWrite && draft?.editable && hasRecruitableFeature && publishMode === 'public'" @submit.prevent="publishDraft">
          <fieldset :disabled="busy || consulting || !!dirty || stale">
            <legend>공개 모집</legend>
            <label>모집 마감 (현지 시각)<input v-model="deadline" type="datetime-local" required></label>
            <label><input v-model="confirmed" type="checkbox" required> 닉네임과 저장한 의뢰 내용, 예산, 희망 완료일을 공개합니다. 연락처 등 개인 정보가 없는지 확인했어요.</label>
            <button class="button primary" :disabled="!confirmed">공고 등록</button>
          </fieldset>
        </form>
        <div v-if="draft && !draft.editable" class="actions">
          <RouterLink v-if="publishedPostingId" :to="{ name: 'posting-detail', params: { id: publishedPostingId }, query: { from: 'postings' } }" class="button-link primary">등록한 공고 확인</RouterLink>
          <RouterLink :to="{ name: 'postings' }" class="button-link">내 공고 보기</RouterLink>
          <RouterLink :to="{ name: 'intake', query: { box: 'sent' } }" class="button-link">보낸 초대 보기</RouterLink>
        </div>
        <form v-if="canWrite && draft?.editable && draft.items.length && publishMode === 'direct'" @submit.prevent="sendInvite">
          <fieldset :disabled="busy || consulting || !!dirty || stale">
            <legend>개발자 직접 초대</legend>
            <label>개발자 로그인 아이디<input v-model="invitee" required maxlength="100" autocomplete="off"></label>
            <button class="button primary" type="submit">저장한 초안으로 초대</button>
          </fieldset>
        </form>
      </div>
    </section>
    <section v-if="inInbox" ref="linkedInvitation" class="account-panel" :aria-label="inboxTitle" tabindex="-1">
      <RouterLink v-if="invitationId" :to="{ name: 'intake', query: { box: box === 'SENT' ? 'sent' : 'received' } }" class="text-link">전체 초대 보기</RouterLink>
      <p v-else-if="box === 'RECEIVED' && auth.member" class="muted">초대받을 때 쓰는 아이디 <strong>{{ auth.member.loginId }}</strong></p>
      <p v-if="!busy && !error && !invitations.length">표시할 초대가 없어요.</p>
      <article v-for="row in invitations" :key="row.invitationId">
        <h3>{{ row.draftSnapshot.title }}</h3>
        <div class="section-heading">
          <span class="badge" :data-state="row.status">{{ states[row.status] ?? row.status }}</span>
          <p class="muted">응답 기한 {{ new Date(row.expiresAt).toLocaleString('ko-KR', { timeZone: 'Asia/Seoul' }) }} (한국 시간)</p>
        </div>
        <p class="muted">초대자 {{ row.senderNickname ?? '#' + row.senderId }} ({{ row.senderSide === 'DEVELOPER' ? '개발자' : '의뢰인' }}) · {{ row.entryMode === 'REGISTER_EXISTING' ? '기존 계약 등록' : '새 계약 협의' }}</p>
        <template v-if="(row.senderId === auth.member?.memberId || row.status === 'ACCEPTED') && row.draftSnapshot.items">
          <p>{{ row.draftSnapshot.brief }}</p>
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
  </div>
</template>

<style scoped>
.sent-link { margin-bottom: 12px; }
.intake-page { max-width: 900px; overflow-wrap: anywhere; }
.intake-page fieldset, .intake-page article { display: grid; gap: 12px; min-width: 0; }
.intake-page form > fieldset { margin: 0; border: 0; padding: 0; }
.intake-page fieldset fieldset { border: 1px solid var(--border); border-radius: 8px; }
.intake-page fieldset button { justify-self: start; }
.intake-page article, .publish-controls { padding-top: 15px; border-top: 1px solid var(--border); }
.draft-list { display: grid; gap: 8px; list-style: none; padding: 0; margin: 0 0 14px; }
.draft-list button { width: 100%; justify-content: space-between; padding: 13px 15px; text-align: left; }
</style>

<script setup lang="ts">
import DocumentPanel from './DocumentPanel.vue'
import { computed, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import { ApiError, currentMember } from './change-api'
import { watch } from 'vue'
import { publish } from './recruitment'
import { decideInvitation, getDraft, invite, listDrafts, listInvitations, saveDraft } from './intake-api'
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
const member = ref<Awaited<ReturnType<typeof currentMember>> | null>(null)
const drafts = ref<Awaited<ReturnType<typeof listDrafts>>['items']>([])
const draftCursor = ref<string | null>(null)
const invitations = ref<Invitation[]>([])
const invitationCursor = ref<string | null>(null)
const box = ref<'RECEIVED' | 'SENT'>(useRoute().query.box === 'sent' ? 'SENT' : 'RECEIVED')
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
onMounted(() => run(async () => {
  member.value = await currentMember()
  await Promise.all([loadDrafts(), loadInvitations()])
}))
function newDraft() {
  editing.value = true
  draft.value = null
  form.value = blankDraft()
  stale.value = false
}
function editDraft(id: string) {
  return run(async () => {
    draft.value = await getDraft(id)
    form.value = inputFor(draft.value)
    editing.value = true
    stale.value = false
  })
}
function save() {
  if (stale.value) return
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
  if (!selected?.editable || dirty.value || stale.value || !confirmed.value) return
  if (!(Date.parse(deadline.value) > Date.now())) {
    error.value = '모집 마감은 현재 시각 이후로 정해 주세요.'
    return
  }
  return run(async () => {
    await publish(selected, deadline.value, key('publish', [selected.draftId, selected.rowVersion, deadline.value]))
    draft.value = { ...selected, editable: false }
    message.value = '공고를 등록했어요. 공개 모집의 내 공고에서 지원자를 확인하세요.'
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
    box.value = 'SENT'
    await loadInvitations()
    message.value = '선택한 초안으로 개발자에게 초대를 보냈어요.'
  })
}
function decide(row: Invitation, action: 'accept' | 'decline' | 'cancel') {
  return run(async () => {
    const updated = await decideInvitation(row, action, key(action, [row.invitationId, row.snapshotHash]))
    invitations.value = invitations.value.map(item => item.invitationId === updated.invitationId ? updated : item)
    pending = undefined
    message.value = updated.workspaceId ? '초대를 수락했어요. 이제 계약을 협의할 수 있어요.' : '초대 상태를 기록했어요.'
  })
}
</script>

<template>
  <main class="account-page intake-page">
    <h1>의뢰와 초대</h1>
    <p v-if="error" class="account-error" role="alert">{{ error }}</p>
    <p v-if="message" role="status">{{ message }}</p>
    <section class="account-panel">
      <h2>의뢰 초안</h2>
      <button class="button" type="button" :disabled="busy || consulting" @click="newDraft">새 의뢰 작성</button>
      <ul v-if="drafts.length">
        <li v-for="item in drafts" :key="item.draftId">
          <button class="button" type="button" :disabled="busy || consulting" @click="editDraft(item.draftId)">{{ item.title || '제목 없는 초안' }} 열기</button>
        </li>
      </ul>
      <button v-if="draftCursor" class="button" type="button" :disabled="busy" @click="run(() => loadDrafts(true))">초안 더 보기</button>
      <p v-if="editing && !form.items.length">제목과 의뢰 내용을 저장하면 AI 상담을 시작할 수 있어요. 직접 의뢰 항목을 추가해도 돼요.</p>
      <form v-if="editing" @submit.prevent="save">
        <fieldset :disabled="busy || consulting || stale || draft?.editable === false">
          <label>의뢰 제목<input v-model="form.title" required maxlength="160"></label>
          <label>의뢰 내용<textarea v-model="form.brief" required maxlength="4000" rows="3"></textarea></label>
          <label>예산 방식<select v-model="form.budgetMode"><option value="NEGOTIABLE">협의</option><option value="AMOUNT">금액 입력</option></select></label>
          <label v-if="form.budgetMode === 'AMOUNT'">예산 (원)<input v-model.number="form.budgetAmountWon" type="number" min="1" max="999999999999999" required></label>
          <label>희망 납기<select v-model="form.deadlineMode"><option value="NEGOTIABLE">협의</option><option value="DATE">날짜 입력</option></select></label>
          <label v-if="form.deadlineMode === 'DATE'">희망 완료일<input v-model="form.desiredCompletionDate" type="date" required></label>
          <fieldset v-for="(item,index) in form.items" :key="index">
            <legend>의뢰 항목 {{ index + 1 }}</legend>
            <label>항목 이름<input v-model="item.title" required maxlength="160"></label>
            <label>항목 종류<select v-model="item.kind"><option value="FEATURE">기능</option><option value="CONDITION">조건</option></select></label>
            <label>이용 대상<select v-model="item.audience"><option value="COMMON">공통</option><option value="CUSTOMER">고객</option><option value="OWNER">운영자</option></select></label>
            <label>범위 상태<select v-model="item.state"><option value="KNOWN">정해짐</option><option value="UNDECIDED">미정</option><option value="EXCLUDED">제외</option></select></label>
            <label>항목 내용<textarea v-model="item.text" :required="item.state === 'KNOWN'" maxlength="2000" rows="2"></textarea></label>
            <button v-if="form.items.length > 0" class="button" type="button" @click="form.items.splice(index, 1)">이 항목 제거</button>
          </fieldset>
          <button class="button" type="button" :disabled="form.items.length >= 50" @click="form.items.push(blankItem())">의뢰 항목 추가</button>
          <button class="button primary" type="submit">의뢰 초안 저장</button>
        </fieldset>
      </form>
      <DocumentPanel v-if="editing && draft" :key="draft.draftId" scope="draft" :target-id="draft.draftId"
        :upload-disabled="!draft.editable" />
      <ConsultPanel v-if="editing && draft?.editable && !dirty && !stale" :key="draft.draftId + ':' + draft.rowVersion"
        :draft="draft" @working="consulting = $event" @updated="editDraft" />
      <p v-if="dirty && draft?.consultationAnswers?.length">의뢰 내용을 직접 수정해 저장하면 기존 상담 답변이 초기화돼요.</p>
      <form v-if="editing && draft?.editable && draft.items.length" @submit.prevent="publishDraft">
        <fieldset :disabled="busy || consulting || !!dirty || stale">
          <legend>공개 모집</legend>
          <label>모집 마감 (현지 시각)<input v-model="deadline" type="datetime-local" required></label>
          <label><input v-model="confirmed" type="checkbox" required> 닉네임과 저장한 의뢰 내용, 예산, 희망 완료일을 공개합니다. 연락처 등 개인 정보가 없는지 확인했어요.</label>
          <button class="button primary" :disabled="!confirmed">공고 등록</button>
        </fieldset>
      </form>
      <RouterLink :to="{ name: 'recruitment' }">공개 모집과 내 공고 보기</RouterLink>
      <p v-if="draft && !draft.editable">초대가 수락됐거나 공고에 연결된 의뢰 초안이에요.</p>
      <form v-if="editing && draft?.editable && draft.items.length" @submit.prevent="sendInvite">
        <fieldset :disabled="busy || consulting || !!dirty || stale">
          <legend>개발자 직접 초대</legend>
          <label>개발자 로그인 아이디<input v-model="invitee" required maxlength="100" autocomplete="off"></label>
          <button class="button primary" type="submit">저장한 초안으로 초대</button>
        </fieldset>
        <p v-if="dirty">변경 내용을 저장한 뒤 초대할 수 있어요.</p>
      </form>
    </section>
    <section class="account-panel" aria-labelledby="invitations-title">
      <h2 id="invitations-title">초대</h2>
      <p v-if="member">나를 직접 초대할 때 쓰는 아이디 <strong>{{ member.loginId }}</strong></p>
      <label>초대함<select v-model="box" :disabled="busy" @change="run(() => loadInvitations())">
        <option value="RECEIVED">받은 초대</option><option value="SENT">보낸 초대</option>
      </select></label>
      <p v-if="!invitations.length">표시할 초대가 없어요.</p>
      <article v-for="row in invitations" :key="row.invitationId">
        <h3>{{ row.draftSnapshot.title }}</h3>
        <p>초대한 회원 #{{ row.senderId }} · 초대받은 회원 #{{ row.recipientId }}</p>
        <p>{{ states[row.status] ?? row.status }} · 응답 기한 {{ new Date(row.expiresAt).toLocaleString('ko-KR', { timeZone: 'Asia/Seoul' }) }} (한국 시간)</p>
        <p>{{ row.draftSnapshot.brief }}</p>
        <details><summary>초대에 포함된 의뢰 항목</summary><ul>
          <li v-for="item in row.draftSnapshot.items" :key="item.itemId ?? item.title">{{ item.title }} ({{ item.state === 'EXCLUDED' ? '제외' : item.state === 'UNDECIDED' ? '미정' : '정해짐' }}) · {{ item.text }}</li>
        </ul></details>
        <RouterLink v-if="row.workspaceId" :to="{ name: 'initial-contract', params: { id: row.invitationId } }">계약 협의 열기</RouterLink>
        <template v-else-if="row.status === 'PENDING' && row.basisCurrent">
          <div v-if="box === 'RECEIVED'" class="actions">
            <button class="button primary" type="button" :disabled="busy" @click="decide(row, 'accept')">초대 수락하고 계약 협의 시작</button>
            <button class="button" type="button" :disabled="busy" @click="decide(row, 'decline')">초대 거절</button>
          </div>
          <button v-else class="button" type="button" :disabled="busy" @click="decide(row, 'cancel')">초대 취소</button>
        </template>
      </article>
      <button v-if="invitationCursor" class="button" type="button" :disabled="busy" @click="run(() => loadInvitations(true))">초대 더 보기</button>
    </section>
  </main>
</template>

<style scoped>
.intake-page { width: min(740px, calc(100% - 2rem)); overflow-wrap: anywhere; }
h2, h3, p, ul { margin: 0; }
fieldset, article { display: grid; gap: .6rem; min-width: 0; }
fieldset { border: 1px solid var(--border); border-radius: .45rem; }
article { border-top: 1px solid var(--border); padding-top: .75rem; }
input, select, textarea { font: inherit; }
select, textarea { width: 100%; padding: .55rem; border: 1px solid var(--border); border-radius: .4rem; }
.actions { display: flex; flex-wrap: wrap; gap: .5rem; }
</style>

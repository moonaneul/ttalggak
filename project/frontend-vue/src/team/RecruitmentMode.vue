<script setup lang="ts">
import DateInput from './DateInput.vue'
import { CalendarDays, Megaphone } from 'lucide-vue-next'
import HelpTip from "./HelpTip.vue"
import { computed, ref } from 'vue'
import type { RequestItem } from './intake-api'
import { recruitmentStatus } from './intake-status'

const props = defineProps<{
  items: RequestItem[]; dirty: boolean; busy: boolean; stale: boolean
  requestDeveloper: boolean; inviteSent: boolean; inviteError: string
}>()
const mode = defineModel<'public' | 'direct' | null>('mode', { required: true })
const deadline = defineModel<string>('deadline', { required: true })
const confirmed = defineModel<boolean>('confirmed', { required: true })
const invitee = defineModel<string>('invitee', { required: true })
const emit = defineEmits<{
  add: []; locate: [index: number, field?: string]; save: []; invite: []; publish: []
}>()
const confirmDialog = ref<HTMLDialogElement>()
const checkedId = ref('')
const validId = computed(() => /^[a-z0-9_]{4,20}$/.test(invitee.value.trim()))
function reviewInvite() {
  checkedId.value = invitee.value.trim()
  if (validId.value) confirmDialog.value?.showModal()
}
function confirmInvite() {
  confirmDialog.value?.close()
  if (checkedId.value && checkedId.value === invitee.value.trim() && !props.busy) emit('invite')
}
const readiness = computed(() => recruitmentStatus(props.items))
const correctable = computed(() => props.items.findIndex(item =>
  item.state !== 'EXCLUDED' && item.kind === 'CONDITION'))
const missingPublic = computed(() => mode.value !== 'direct' && !readiness.value.canPublish)
</script>

<template>
  <div class="publish-controls">
    <div class="workflow-bar">
      <h2><HelpTip label="모집 방식"><template #anchor>개발자 모집</template><template v-if="mode === 'direct'">공고 없이 한 명을 초대해요. 수락하면 계약 협의를 시작해요.</template>
        <template v-else-if="requestDeveloper">공고를 올린 뒤 선택한 개발자에게 지원을 요청할 수 있어요.</template>
        <template v-else>공고를 올리거나 직접 초대하세요. 보내기 전까지는 방식을 바꿀 수 있어요.</template></HelpTip></h2>
    </div>
    <div class="mode-switch" role="group" aria-label="모집 방식">
      <button type="button" :aria-pressed="mode === 'public'" @click="mode = 'public'">공고 올리기</button>
      <button type="button" :aria-pressed="mode === 'direct'" @click="mode = 'direct'">개발자 직접 초대</button>
    </div>
    <div v-if="stale" class="next-step">초안 목록에서 최신 내용을 다시 열어 주세요.</div>
    <div v-else-if="readiness.incomplete >= 0" class="next-step">
      <span>{{ readiness.incomplete + 1 }}번째 작업을 완성하거나 지워 주세요.</span>
      <button type="button" :disabled="busy" @click="emit('locate', readiness.incomplete)">미완성 항목 보기</button>
    </div>
    <div v-else-if="missingPublic || !readiness.direct" class="next-step">
      <span v-if="!items.length">맡길 작업을 직접 추가하세요. AI 상담 결과가 있다면 제안의 체크박스를 선택한 뒤 반영할 수도 있어요.</span>
      <span v-else>공고에 포함하거나 협의할 기능이 1개 이상 필요해요.</span>
      <button type="button" :disabled="busy" @click="emit('add')">맡길 작업 추가</button>
      <small v-if="!mode && readiness.direct && !dirty">직접 초대 가능</small>
      <button v-if="correctable >= 0" type="button" :disabled="busy"
          @click="emit('locate', correctable, '[data-kind]')">항목 {{ correctable + 1 }} 종류 확인</button>
    </div>
    <p v-else-if="mode === 'public' && inviteSent" class="muted">공고를 올리면 기존 초대는 수락할 수 없어요.</p>
    <p v-else-if="inviteSent && mode === 'direct'" class="muted">초대 답변 대기 중 · 수락 전까지 취소 가능</p>
  </div>
  <form v-if="!stale && mode === 'public'" @submit.prevent="emit('publish')">
    <fieldset :disabled="busy">
      <legend class="public-title"><span class="badge" data-state="OPEN"><Megaphone :size="17" aria-hidden="true" /> 공개 모집</span></legend>
      <label class="closing-time"><span><CalendarDays :size="17" aria-hidden="true" /> 모집 마감 일시</span><DateInput confirm-picker aria-label="모집 마감 일시" v-model="deadline" type="datetime-local" required /></label>
      <label class="publish-check"><input v-model="confirmed" type="checkbox" required> 닉네임·의뢰 내용·예산·희망 완료일 공개에 동의하며, 개인정보가 없는지 확인했어요.</label>
      <button class="button primary" :disabled="!confirmed || !deadline || !readiness.canPublish">공고 등록</button>
      <small>등록하면 작성한 내용을 함께 저장하고 공개해요.</small>
    </fieldset>
  </form>
  <form v-if="!stale && readiness.direct && mode === 'direct' && !inviteSent" @submit.prevent="reviewInvite">
    <fieldset :disabled="busy">
      <legend class="sr-only">개발자 직접 초대</legend>
      <label>개발자 로그인 아이디<input id="direct-recipient" v-model="invitee" required maxlength="100" autocapitalize="none" spellcheck="false" autocomplete="off"></label>
      <p v-if="invitee.trim() && !validId" class="muted">아이디는 영문 소문자, 숫자, 밑줄로 4~20자예요.</p>
      <p v-else-if="inviteError" class="error" role="alert">{{ inviteError }}</p>
      <button class="button primary" type="button" :disabled="!validId" @click="reviewInvite">초대할 아이디 확인</button>
    </fieldset>
  </form>
  <dialog ref="confirmDialog" class="modal" aria-labelledby="invite-review">
    <h2 id="invite-review">이 아이디로 초대를 보낼까요?</h2>
    <p class="recipient">{{ checkedId }}</p>
    <p>아이디를 잘못 입력하면 다른 회원이 초대를 받아요. 상대가 수락하기 전까지만 보낸 초대에서 취소할 수 있어요.</p>
    <div class="actions">
      <button type="button" autofocus @click="confirmDialog?.close()">다시 입력</button>
      <button type="button" class="primary" :disabled="busy || stale || inviteSent || mode !== 'direct' || checkedId !== invitee.trim()" @click="confirmInvite">초대 보내기</button>
    </div>
  </dialog>
</template>

<style scoped>
.publish-controls { padding-top:15px; border-top:1px solid var(--border); }
form > fieldset { display:grid; gap:12px; margin:0; border:0; padding:0; min-width:0; }
fieldset button { justify-self:start; }
.publish-controls { display:grid; gap:12px; margin-bottom:16px; }
.publish-controls :is(h2,p) { margin:0; }
.mode-switch { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:6px; background:var(--soft); border-radius:10px; padding:5px; }
.publish-controls .mode-switch button { border:1px solid transparent; background:transparent; }
.publish-controls .mode-switch button[aria-pressed=true] { background:var(--ink); color:white; }
.next-step { display:grid; justify-items:start; gap:10px; padding:14px; border-radius:10px; background:var(--yellow-soft); line-height:1.55; }
.team-app .public-title { padding:0; margin-bottom:14px; }
.team-app .public-title .badge { font-size:14px; }
.team-app .closing-time { display:flex; flex-wrap:wrap; align-items:center; justify-content:space-between; gap:12px; font-weight:700; }
.team-app .closing-time input { width:min(100%,320px); min-width:0; }
.team-app .publish-check { padding-block:16px; border-top:1px solid var(--border); font-size:14px; line-height:1.6; }
.team-app fieldset button { justify-self:end; }
.recipient { background:var(--soft); padding:16px; border-radius:10px; overflow-wrap:anywhere; font-size:19px; font-weight:700; }
.modal .actions { margin-top:22px; }
.team-app .public-title .badge,.closing-time span { display:inline-flex; gap:8px; align-items:center; }
</style>

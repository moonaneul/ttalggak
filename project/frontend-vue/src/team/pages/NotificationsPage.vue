<script setup lang="ts">
import { Bell, Check, CheckCheck } from 'lucide-vue-next'
import { computed, onMounted, ref } from 'vue'
import type { RouteLocationRaw } from 'vue-router'
import { notifications, readNotification, readNotifications, errorMessage, type Notice } from '../policy-api'
import { workspaceHistoryRoute } from '../dashboard-links'
const rows = ref<Notice[]>([])
const cursor = ref<string | null>(null)
const operation = ref<'load' | 'read' | null>(null)
const busy = computed(() => operation.value !== null)
const batchReadLimit = ref(0)
const unread = computed(() => rows.value.filter(row => !row.readAt))
const error = ref('')
const announcement = ref('')
const noticeTitles: Record<string, string> = {
  NEGOTIATION_CLOSED: '상대방이 계약 협의를 종료했어요',
  POSTING_REVISED: '지원한 공고의 조건이 변경되었어요',
  POSTING_CANCELED: '지원한 공고의 모집이 취소되었어요',
  APPLICATION_RECONFIRM_REQUIRED: '지원서를 다시 확인해 주세요',
  AI_RECOMMENDED: 'AI 추천 후보에 포함됐어요',
  SELECTION_OFFER_RECEIVED: '의뢰인이 선정 요청을 보냈어요',
  SELECTION_OFFER_ACCEPTED: '개발자가 선정 요청을 수락했어요',
  SELECTION_OFFER_DECLINED: '개발자가 선정 요청을 거절했어요',
  SELECTION_OFFER_CANCELED: '의뢰인이 선정 요청을 취소했어요',
  SUPPORT_INVITATION_RECEIVED: '의뢰인이 공고에 지원해 달라고 요청했어요',
  SUPPORT_INVITATION_DECLINED: '개발자가 지원 요청을 거절했어요',
  SUPPORT_INVITATION_CANCELED: '의뢰인이 지원 요청을 취소했어요',
  DIRECT_INVITATION_RECEIVED: '의뢰인이 직접 초대를 보냈어요',
  DIRECT_INVITATION_ACCEPTED: '개발자가 직접 초대를 수락했어요',
  DIRECT_INVITATION_DECLINED: '개발자가 직접 초대를 거절했어요',
  DIRECT_INVITATION_CANCELED: '의뢰인이 직접 초대를 취소했어요',
  APPLICATION_NOT_SELECTED: '이번 공고는 다른 지원자와 계약이 확정됐어요',
  APPLICATION_RECEIVED: '내 공고에 새 지원서가 도착했어요',
  APPLICATION_REVISED: '개발자가 지원서를 다시 제출했어요',
  CLARIFICATION_ASKED: '의뢰인이 지원서에 질문을 남겼어요',
  CLARIFICATION_REPLIED: '개발자가 질문에 답변했어요',
  INITIAL_AGREEMENT_SUBMITTED: '의뢰인이 계약안을 보냈어요',
  INITIAL_AGREEMENT_CONFIRMED: '양측이 동의해 계약이 확정됐어요',
  INITIAL_AGREEMENT_REJECTED: '개발자가 최초 계약안을 거절했어요',
  INITIAL_AGREEMENT_WITHDRAWN: '의뢰인이 최초 계약안을 철회했어요',
  WORK_REQUEST_RECEIVED: '의뢰인이 변경 요청을 등록했어요',
  CHANGE_PROPOSAL_SUBMITTED: '상대방이 개정 계약안을 보냈어요',
  CHANGE_AGREEMENT_CONFIRMED: '개정 계약이 확정됐어요',
  CHANGE_PROPOSAL_REJECTED: '상대방이 개정 계약안을 거절했어요',
  CHANGE_PROPOSAL_WITHDRAWN: '상대방이 개정 계약안을 철회했어요',
  INSPECTION_REQUESTED: '개발자가 납품본의 검수를 요청했어요',
  INSPECTION_CORRECTIONS_REQUESTED: '의뢰인이 납품본의 수정을 요청했어요',
  INSPECTION_ACCEPTED: '의뢰인이 납품본을 검수하고 합격 처리했어요',
  INSPECTION_HELP_REQUESTED: '의뢰인이 검수에 필요한 설명이나 증빙을 요청했어요',
  INSPECTION_HELP_REPLIED: '개발자가 검수 도움 요청에 답했어요',
  PAYMENT_RECORDED: '의뢰인이 지급 기록을 등록했어요',
  PAYMENT_RECEIPT_CONFIRMED: '개발자가 지급액 수령을 확인했어요',
  PAYMENT_RECHECK_REQUESTED: '개발자가 지급 기록의 재확인을 요청했어요',
  PROJECT_COMPLETED: '의뢰인이 프로젝트를 완료했어요',
  EARLY_CLOSURE_PROPOSED: '상대가 중도 종료안을 보냈어요',
  EARLY_CLOSURE_APPROVED: '양측 합의로 프로젝트를 중도 종료했어요',
  EARLY_CLOSURE_REJECTED: '상대가 중도 종료안을 거절했어요',
  EARLY_CLOSURE_WITHDRAWN: '상대가 중도 종료안을 철회했어요',
  FEEDBACK_AVAILABLE: '서로의 거래 후기를 확인할 수 있어요',
}
const paymentLinks: Record<string, string> = {
  PAYMENT_RECORDED: '지급 기록 보기',
  PAYMENT_RECEIPT_CONFIRMED: '수령 확인 보기',
  PAYMENT_RECHECK_REQUESTED: '재확인 요청 보기',
}
const initialContractLinks: Record<string, string> = {
  INITIAL_AGREEMENT_SUBMITTED: '제출된 계약안 확인',
  INITIAL_AGREEMENT_REJECTED: '거절된 계약안 보기',
  INITIAL_AGREEMENT_WITHDRAWN: '철회된 계약안 보기',
}
const changeContractLinks: Record<string, string> = {
  CHANGE_PROPOSAL_SUBMITTED: '개정 계약안 확인',
  CHANGE_AGREEMENT_CONFIRMED: '개정 계약안 확인',
  CHANGE_PROPOSAL_REJECTED: '거절된 개정안 보기',
  CHANGE_PROPOSAL_WITHDRAWN: '철회된 개정안 보기',
}
const recordId = /^[1-9][0-9]{0,18}$/
const event = (row: Notice) => row.eventKey.split(':', 1)[0]
const title = (row: Notice) => noticeTitles[event(row)] ?? '새로운 안내가 도착했어요'
function noticeLink(row: Notice): { to: RouteLocationRaw; label: string } | undefined {
  if (!row.targetId || !recordId.test(row.targetId)) return
  const [type, referenceId, relatedId] = row.eventKey.split(':')
  if (row.targetKind === 'DIRECT_INVITATION' && row.targetId === referenceId && recordId.test(referenceId ?? '')) {
    if (type === 'DIRECT_INVITATION_ACCEPTED' && recordId.test(relatedId ?? '')) {
      return {
        to: { name: 'initial-contract', params: { id: referenceId }, query: { workspace: relatedId } },
        label: '계약 협의 열기',
      }
    }
    if (type === 'DIRECT_INVITATION_DECLINED') {
      return { to: { name: 'intake', query: { box: 'sent', invitation: referenceId } }, label: '거절된 초대 보기' }
    }
    if (type === 'DIRECT_INVITATION_RECEIVED' || type === 'DIRECT_INVITATION_CANCELED') {
      return {
        to: { name: 'intake', query: { invitation: referenceId } },
        label: type === 'DIRECT_INVITATION_RECEIVED' ? '받은 초대 확인' : '취소된 초대 보기',
      }
    }
  }
  const initialLabel = initialContractLinks[type]
  if (initialLabel && row.targetId && recordId.test(referenceId ?? '')) {
    if (relatedId && !recordId.test(relatedId)) return
    if (type !== 'INITIAL_AGREEMENT_SUBMITTED' && !recordId.test(relatedId ?? '')) return
    const params = { id: row.targetId }
    const query = { proposal: referenceId, workspace: relatedId }
    if (row.targetKind === 'APPLICATION') return { to: { name: 'selected-contract', params, query }, label: initialLabel }
    if (row.targetKind === 'DIRECT_INVITATION') return { to: { name: 'initial-contract', params, query }, label: initialLabel }
  }
  if (type === 'INITIAL_AGREEMENT_CONFIRMED' && row.targetKind === 'WORKSPACE' && row.targetId) {
    return { to: { name: 'projects', query: { workspace: row.targetId, section: 'contract' } }, label: '확정 계약 보기' }
  }
  if (row.targetKind === 'WORKSPACE' && row.targetId && recordId.test(referenceId ?? '')) {
    const workspace = row.targetId
    if (type === 'WORK_REQUEST_RECEIVED')
      return { to: { name: 'projects', query: { workspace, request: referenceId } }, label: '변경 요청 확인' }
    if (changeContractLinks[type])
      return { to: { name: 'projects', query: { workspace, proposal: referenceId } }, label: changeContractLinks[type] }
    const inspectionLabels: Record<string, string> = {
      INSPECTION_REQUESTED: '검수 요청 확인',
      INSPECTION_CORRECTIONS_REQUESTED: '수정 요청 확인',
      INSPECTION_ACCEPTED: '검수 결과 보기',
    }
    if (inspectionLabels[type])
      return { to: { name: 'projects', query: { workspace, inspection: referenceId } }, label: inspectionLabels[type] }
    if ((type === 'INSPECTION_HELP_REQUESTED' || type === 'INSPECTION_HELP_REPLIED') && recordId.test(relatedId ?? '')) {
      return {
        to: { name: 'projects', query: { workspace, inspection: referenceId, help: relatedId } },
        label: type === 'INSPECTION_HELP_REQUESTED' ? '검수 도움 요청 확인' : '검수 도움 답변 보기',
      }
    }
    if (paymentLinks[type])
      return { to: { name: 'projects', query: { workspace, payment: referenceId } }, label: paymentLinks[type] }
    if (['EARLY_CLOSURE_PROPOSED', 'EARLY_CLOSURE_APPROVED', 'EARLY_CLOSURE_REJECTED', 'EARLY_CLOSURE_WITHDRAWN'].includes(type))
      return { to: { name: 'projects', query: { workspace, section: 'closure', closure: referenceId } }, label: '중도 종료안 보기' }
    if (type === 'PROJECT_COMPLETED' && referenceId === workspace)
      return { to: { name: 'projects', query: { workspace, section: 'completion' } }, label: '프로젝트 완료 이력 보기' }
    if (type === 'NEGOTIATION_CLOSED' && referenceId === workspace)
      return { to: workspaceHistoryRoute(workspace), label: '종료된 협의 보기' }
    if (type === 'FEEDBACK_AVAILABLE' && referenceId === workspace)
      return { to: { name: 'projects', query: { workspace, section: 'feedback' } }, label: '거래 후기 확인' }
  }
  if (row.targetKind === 'APPLICATION' && row.targetId) {
    const query = { application: row.targetId }
    if (type === 'APPLICATION_REVISED' && recordId.test(row.targetId) && recordId.test(referenceId ?? '')) {
      return {
        to: { name: 'application-history', params: { applicationId: row.targetId }, query: { revision: referenceId } },
        label: '다시 제출한 지원서 보기',
      }
    }
    if (type === 'APPLICATION_RECEIVED' || type === 'CLARIFICATION_REPLIED') {
      if (!/^[1-9][0-9]{0,18}$/.test(referenceId ?? '')) return
      return {
        to: { name: 'posting-applicants', params: { id: referenceId }, query },
        label: type === 'APPLICATION_RECEIVED' ? '지원서 확인' : '답변 확인',
      }
    }
    if (type === 'SELECTION_OFFER_ACCEPTED' && recordId.test(referenceId ?? '') && recordId.test(relatedId ?? '')) {
      return {
        to: { name: 'selected-contract', params: { id: row.targetId }, query: { workspace: relatedId } },
        label: '계약 협의 열기',
      }
    }
    const selectionQuery = { ...query, offer: referenceId }
    if (type === 'SELECTION_OFFER_DECLINED' && recordId.test(referenceId ?? '') && recordId.test(relatedId ?? '')) {
      return {
        to: { name: 'posting-applicants', params: { id: relatedId }, query: selectionQuery },
        label: '선정 거절 확인',
      }
    }
    if ((type === 'SELECTION_OFFER_RECEIVED' || type === 'SELECTION_OFFER_CANCELED') && recordId.test(referenceId ?? '')) {
      return {
        to: { name: 'applications', query: selectionQuery },
        label: type === 'SELECTION_OFFER_RECEIVED' ? '선정 요청 확인' : '선정 취소 확인',
      }
    }
    const to = { name: 'applications', query }
    if (type === 'CLARIFICATION_ASKED') return { to, label: '질문 확인' }
    if (type === 'APPLICATION_NOT_SELECTED') return { to, label: '내 지원 결과 확인' }
    if (type === 'APPLICATION_RECONFIRM_REQUIRED') return { to, label: '지원서 확인' }
  }
  if (row.targetKind === 'POSTING' && row.targetId) {
    const to = { name: 'recruitment', query: { posting: row.targetId } }
    if (type === 'AI_RECOMMENDED') return { to, label: '추천 공고 보기' }
    if (type === 'SUPPORT_INVITATION_RECEIVED') {
      const query = /^[1-9][0-9]{0,18}$/.test(referenceId ?? '') ? { request: referenceId } : {}
      return { to: { name: 'support-requests', query }, label: '받은 지원 요청 확인' }
    }
    if (recordId.test(referenceId ?? '') && recordId.test(row.targetId)) {
      const query = { request: referenceId, posting: row.targetId }
      if (type === 'SUPPORT_INVITATION_DECLINED')
        return { to: { name: 'support-requests', query: { ...query, box: 'sent' } }, label: '거절된 지원 요청 보기' }
      if (type === 'SUPPORT_INVITATION_CANCELED')
        return { to: { name: 'support-requests', query }, label: '취소된 지원 요청 보기' }
    }
    if (type === 'POSTING_REVISED' && recordId.test(row.targetId))
      return { to: { name: 'posting-detail', params: { id: row.targetId }, query: { from: 'notifications' } }, label: '변경된 공고 내용 확인' }
    if (recordId.test(row.targetId)) return {
      to: { name: 'posting-detail', params: { id: row.targetId }, query: { from: 'notifications' } },
      label: '공고 내용 확인',
    }
  }
}
const entries = computed(() => rows.value.map(row => ({ row, link: noticeLink(row) })))
function date(value: string) {
  const time = new Date(value)
  return value && Number.isFinite(time.getTime())
    ? time.toLocaleString('ko-KR', { timeZone: 'Asia/Seoul' })
    : '알림 시각을 확인할 수 없어요.'
}
async function run(kind: 'load' | 'read', work: () => Promise<void>) {
  if (busy.value) return
  operation.value = kind
  error.value = announcement.value = ''
  try { await work() }
  catch (cause) { error.value = errorMessage(cause) }
  finally { operation.value = null }
}

function load(more = false) {
  return run('load', async () => {
    const page = await notifications(more ? cursor.value ?? undefined : undefined)
    rows.value = more ? [...rows.value, ...page.items] : page.items
    cursor.value = page.nextCursor
    const limit = page.batchReadLimit ?? 0
    batchReadLimit.value = Number.isSafeInteger(limit) && limit > 0 ? limit : 0
  })
}

function read(row: Notice) {
  return run('read', async () => {
    await readNotification(row.id)
    row.readAt = new Date().toISOString()
  })
}

function readVisible() {
  const limit = batchReadLimit.value
  const pending = unread.value
  if (!limit || !pending.length) return
  return run('read', async () => {
    for (let i = 0; i < pending.length; i += limit) {
      const batch = pending.slice(i, i + limit)
      await readNotifications(batch.map(row => row.id))
      const readAt = new Date().toISOString()
      for (const row of batch) row.readAt = readAt
    }
    announcement.value = `알림 ${pending.length}개를 읽음으로 표시했어요.`
  })
}
onMounted(() => load())
</script>
<template>
  <div class="page-head">
    <h1>내 알림</h1>
    <div class="actions">
      <button v-if="batchReadLimit && rows.length" type="button" :disabled="busy || !unread.length" @click="readVisible">
        <CheckCheck :size="16" aria-hidden="true" /> 표시된 알림 모두 읽음
      </button>
      <button type="button" :disabled="busy" @click="load()">새로고침</button>
    </div>
  </div>
  <p v-if="batchReadLimit && rows.length" class="muted">모두 읽음은 지금 불러온 알림에만 적용돼요. 할 일과 응답 상태는 바뀌지 않아요.</p>
  <p v-if="error" role="alert" class="error">{{ error }}</p>
  <p v-if="operation === 'load'" role="status">알림을 확인하는 중…</p>
  <p v-else-if="operation === 'read'" role="status">읽음 처리 중…</p>
  <p v-else-if="announcement" role="status" class="muted">{{ announcement }}</p>
  <section v-if="!busy && !error && !rows.length" class="panel empty"><Bell :size="28" aria-hidden="true" /><h2>새로운 알림이 없어요</h2><p class="muted">지원한 공고나 프로젝트의 변경 사항을 이곳에서 확인할 수 있어요.</p></section>
  <ul class="notice-list">
    <li v-for="{ row, link } in entries" :key="row.id" class="panel notice" :class="{ unread: !row.readAt }">
      <span class="notice-dot" aria-hidden="true"></span>
      <div>
        <span class="badge">{{ row.readAt ? '확인함' : '새 알림' }}</span>
        <h2>{{ title(row) }}</h2>
        <p class="muted">{{ date(row.createdAt) }}</p>
        <RouterLink v-if="event(row) === 'POSTING_REVISED' && row.targetId && recordId.test(row.targetId)"
          :to="{ name: 'recruitment', query: { posting: row.targetId } }" class="text-link" @click="!row.readAt && read(row)">변경된 공고와 지원서 보기</RouterLink>
        <RouterLink v-if="link" :to="link.to" class="text-link" @click="!row.readAt && read(row)">{{ link.label }}</RouterLink>
      </div>
      <button v-if="!row.readAt" :disabled="busy" @click="read(row)"><Check :size="15" aria-hidden="true" /> 읽음 처리</button>
    </li>
  </ul>
  <button v-if="cursor" :disabled="busy" @click="load(true)">알림 더 보기</button>
</template>

<style scoped>
.notice .text-link + .text-link { margin-inline-start: 12px; }
.notice > button { flex-shrink: 0; }
@media (max-width: 480px) {
  .notice .text-link + .text-link { display: block; margin-inline-start: 0; }
}
</style>

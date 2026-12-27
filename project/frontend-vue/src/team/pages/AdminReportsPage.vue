<script setup lang="ts">
import { displayText } from "../display-label"
import HelpTip from '../HelpTip.vue'
import { onMounted, ref } from 'vue'
import { errorMessage } from '../policy-api'
import { adminReports, recordReportGuidance, reportReasons, reportStatuses, reportKinds, type AdminReport, type ReportStatus, type ReportKind } from '../report-api'

const items = ref<AdminReport[]>([])
const status = ref<ReportStatus | ''>('RECEIVED')
const kind = ref<ReportKind | ''>('')
const actionLabels: Record<string,string> = { REPORT_GUIDANCE: '안내', TRADE_RESTRICTED: '거래 제한', TRADE_RESTRICTION_RELEASED: '제한 해제' }
const cursor = ref<string | null>(null)
const busy = ref(false)
const error = ref('')
const notice = ref('')
const openReport = ref('')
const reason = ref('')
const clock = new Intl.DateTimeFormat('ko-KR', { dateStyle: 'medium', timeStyle: 'short' })
let attempt: { body: string; key: string } | undefined

async function fetchPage(more = false) {
  const page = await adminReports(status.value, more ? cursor.value ?? undefined : undefined, kind.value)
  items.value = more ? [...items.value, ...page.items] : page.items
  cursor.value = page.nextCursor
}

async function load(more = false) {
  if (busy.value) return
  busy.value = true
  error.value = ''
  if (!more) {
    items.value = []
    cursor.value = null
    openReport.value = ''
  }
  try { await fetchPage(more) }
  catch (cause) { error.value = errorMessage(cause) }
  finally { busy.value = false }
}

function open(item: AdminReport) {
  openReport.value = item.reportId
  reason.value = ''
  notice.value = ''
  error.value = ''
}

async function resolve(item: AdminReport) {
  const detail = reason.value.trim()
  if (busy.value || item.status === 'RESOLVED' || !detail) return
  const body = JSON.stringify([item.reportId, detail])
  if (attempt?.body !== body) attempt = { body, key: crypto.randomUUID() }
  busy.value = true
  notice.value = ''
  error.value = ''
  try {
    await recordReportGuidance(item.reportId, detail, attempt.key)
    openReport.value = ''
    attempt = undefined
    notice.value = `신고 #${item.reportId}의 처리 기록을 저장했어요.`
    await fetchPage()
  } catch (cause) {
    error.value = errorMessage(cause)
  } finally {
    busy.value = false
  }
}

onMounted(() => load())
</script>

<template>
  <header class="page-head"><h1>신고 관리</h1><button type="button" :disabled="busy" @click="load()">새로고침</button></header>
  <div class="report-filters">
    <label class="report-filter">처리 상태
    <select v-model="status" :disabled="busy" @change="load()">
      <option value="">전체</option>
      <option v-for="(label, code) in reportStatuses" :key="code" :value="code">{{ label }}</option>
    </select>
  </label>
    <label class="report-filter">신고 대상
    <select v-model="kind" :disabled="busy" @change="load()">
      <option value="">전체</option>
      <option v-for="(label, code) in reportKinds" :key="code" :value="code">{{ label }}</option>
    </select>
  </label>
  </div>
  <p v-if="notice" role="status">{{ notice }}</p>
  <p v-if="error" class="error" role="alert">{{ error }}</p>
  <p v-if="busy" role="status">신고를 확인하는 중…</p>
  <p v-else-if="!error && !items.length" class="panel">조건에 맞는 신고가 없어요.</p>
  <ul v-if="items.length" class="report-list">
    <li v-for="item in items" :key="item.reportId" class="panel fields">
      <div class="report-meta">
        <span class="badge" :data-state="item.status">{{ reportStatuses[item.status] }}</span>
        <span>{{ reportKinds[item.targetKind] }} 신고 #{{ item.reportId }}</span>
        <time :datetime="item.createdAt">{{ clock.format(new Date(item.createdAt)) }}</time>
      </div>
      <h2>{{ item.postingTitle ?? item.targetLabel ?? reportKinds[item.targetKind] + ' #' + item.targetId }}</h2>
      <div class="info-block">
        <strong>신고 사유 · {{ reportReasons[item.reasonCode] ?? item.reasonCode }}</strong>
        <p v-if="item.description">{{ displayText(item.description) }}</p>
      </div>
      <div v-if="item.reviewText" class="info-block"><strong>신고된 후기</strong>{{ item.reviewText }}</div>
      <a v-if="item.evidenceUrl && /^https?:\/\//i.test(item.evidenceUrl)" :href="item.evidenceUrl" target="_blank" rel="noopener noreferrer">신고 증빙 열기</a>
      <ul v-if="item.actions?.length" class="fields timeline">
        <li v-for="(action, index) in item.actions" :key="index">
          <strong>{{ actionLabels[action.actionCode] ?? action.actionCode }}</strong>
          <time :datetime="action.createdAt"> {{ clock.format(new Date(action.createdAt)) }}</time>
          <p class="preserve">{{ action.reason }}</p>
        </li>
      </ul>
      <template v-if="item.resolution === 'GUIDANCE' && !item.actions?.length">
        <p>안내 내역을 기록했어요</p>
        <p v-if="item.resolutionReason" class="preserve">{{ item.resolutionReason }}</p>
      </template>
      <form v-else-if="item.status !== 'RESOLVED' && openReport === item.reportId" class="fields" @submit.prevent="resolve(item)">
        <HelpTip label="처리 사유">
          <template #anchor><label :for="'reason-' + item.reportId">처리 사유</label></template>
          관리자만 볼 수 있어요. 저장하면 신고 처리가 끝나요.
        </HelpTip>
        <textarea :id="'reason-' + item.reportId" v-model="reason" rows="3" maxlength="500" required :disabled="busy" />
        <div class="actions">
          <button class="primary" type="submit"  :disabled="busy || !reason.trim()">저장하고 처리 완료</button>
          <button type="button" :disabled="busy" @click="openReport = ''">취소</button>
        </div>
      </form>
      <div class="report-controls">
        <button v-if="item.status !== 'RESOLVED' && openReport !== item.reportId" class="primary" type="button" :disabled="busy" @click="open(item)">처리 사유 기록</button>
      <RouterLink v-if="item.restrictionTargetId" :to="{ name: 'admin-restrictions', query: { kind: item.restrictionTargetKind, id: item.restrictionTargetId, reportId: item.reportId } }" class="button-link">{{ item.restrictionTargetKind === 'MEMBER' ? '회원' : '공고' }} 제한 관리</RouterLink>
      </div>
    </li>
  </ul>
  <button v-if="cursor" type="button" :disabled="busy" @click="load(true)">신고 더 보기</button>
</template>

<style scoped>
.report-filter { display: grid; gap: 6px; max-width: 16rem; margin-bottom: 16px; }
.report-list { display: grid; gap: 12px; list-style: none; padding: 0; }
.report-list h2, .report-list p { margin: 0; }
.report-list li > button { justify-self: start; }
form { max-width: 36rem; }
.report-filters,.report-meta,.report-controls { display:flex; gap:10px; flex-wrap:wrap; align-items:center; }
.report-filter { flex:1; min-width:128px; }
.report-meta,.timeline time { color:var(--muted); font-size:13px; }
.report-meta time { margin-left:auto; }
.report-controls { justify-content:flex-end; }
.report-controls:empty { display:none; }
.report-list > li { min-width:0; overflow-wrap:anywhere; }
.report-list form { max-width:none; border-top:1px solid var(--border); padding-top:16px; gap:8px; }
.report-list form .actions { margin:0; }
.timeline { list-style:none; padding-left:14px; border-left:3px solid var(--green-line); }
</style>

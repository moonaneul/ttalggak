<script setup lang="ts">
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
const clock = new Intl.DateTimeFormat('ko-KR', { dateStyle: 'medium', timeStyle: 'short', timeZone: 'Asia/Seoul' })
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
  <p v-if="notice" role="status">{{ notice }}</p>
  <p v-if="error" class="error" role="alert">{{ error }}</p>
  <p v-if="busy" role="status">신고를 확인하는 중…</p>
  <p v-else-if="!error && !items.length" class="panel">해당 상태의 신고가 없어요.</p>
  <ul v-if="items.length" class="report-list">
    <li v-for="item in items" :key="item.reportId" class="panel fields">
      <div class="actions">
        <h2>{{ item.postingTitle ?? item.targetLabel ?? (reportKinds[item.targetKind] ?? '신고 대상') + ' #' + item.targetId }}</h2>
        <span class="badge">{{ reportStatuses[item.status] ?? '처리 상태 확인 필요' }}</span>
      </div>
      <p class="muted">신고 #{{ item.reportId }} · {{ reportKinds[item.targetKind] ?? '신고 대상' }} #{{ item.targetId }}<template v-if="item.postingRevisionId"> · 접수 당시 공고 기록 #{{ item.postingRevisionId }}</template></p>
      <time :datetime="item.createdAt">{{ clock.format(new Date(item.createdAt)) }}</time>
      <p>{{ reportReasons[item.reasonCode] ?? '신고 사유를 확인할 수 없어요.' }}</p>
      <p v-if="item.description" class="preserve">{{ item.description }}</p>
      <p v-if="item.reviewText" class="preserve">신고된 후기 내용: {{ item.reviewText }}</p>
      <a v-if="item.evidenceUrl && /^https?:\/\//i.test(item.evidenceUrl)" :href="item.evidenceUrl" target="_blank" rel="noopener noreferrer">신고 증빙 열기</a>
      <ul v-if="item.actions?.length" class="fields">
        <li v-for="(action, index) in item.actions" :key="index">
          <strong>{{ actionLabels[action.actionCode] ?? '관리 조치' }}</strong>
          <time :datetime="action.createdAt"> {{ clock.format(new Date(action.createdAt)) }}</time>
          <p class="preserve">{{ action.reason }}</p>
        </li>
      </ul>
      <template v-if="item.resolution === 'GUIDANCE' && !item.actions?.length">
        <p>안내 조치를 기록했어요.</p>
        <p v-if="item.resolutionReason" class="preserve">{{ item.resolutionReason }}</p>
      </template>
      <form v-else-if="item.status !== 'RESOLVED' && openReport === item.reportId" class="fields" @submit.prevent="resolve(item)">
        <p class="muted">안내 조치를 기록해도 회원이나 공고에 제한이 적용되지는 않아요.</p>
        <label>안내 조치 사유<textarea v-model="reason" rows="3" maxlength="500" required :disabled="busy" /></label>
        <div class="actions">
          <button type="submit" :disabled="busy || !reason.trim()">처리 기록 저장</button>
          <button type="button" :disabled="busy" @click="openReport = ''">취소</button>
        </div>
      </form>
      <button v-else-if="item.status !== 'RESOLVED'" type="button" :disabled="busy" @click="open(item)">안내 조치 기록</button>
      <RouterLink v-if="item.restrictionTargetId" :to="{ name: 'admin-restrictions', query: { kind: item.restrictionTargetKind, id: item.restrictionTargetId, reportId: item.reportId } }" class="text-link">{{ item.restrictionTargetKind === 'MEMBER' ? '회원' : '공고' }} 제한·해제 확인</RouterLink>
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
</style>

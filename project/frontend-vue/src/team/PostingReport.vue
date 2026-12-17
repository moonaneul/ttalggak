<script setup lang="ts">
import { ref } from 'vue'
import { errorMessage } from './policy-api'
import { reportPosting, reportReasons, type ReportReason } from './report-api'

const props = defineProps<{ postingId: string; revisionId: string }>()
const reason = ref<ReportReason | ''>('')
const description = ref('')
const busy = ref(false)
const receipt = ref('')
const error = ref('')
let attempt: { body: string; key: string } | undefined

async function submit() {
  if (busy.value || !reason.value || receipt.value) return
  const detail = description.value.trim()
  const body = JSON.stringify([props.postingId, props.revisionId, reason.value, detail])
  if (attempt?.body !== body) attempt = { body, key: crypto.randomUUID() }
  busy.value = true
  error.value = ''
  try {
    const result = await reportPosting(props.postingId, props.revisionId, reason.value, detail, attempt.key)
    receipt.value = result.reportId
  } catch (cause) {
    error.value = errorMessage(cause)
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <details class="panel posting-report">
    <summary>공고 신고</summary>
    <p v-if="receipt" role="status">공고 신고가 접수됐어요. 접수 번호 {{ receipt }}</p>
    <form v-else class="fields" @submit.prevent="submit">
      <label>신고 사유
        <select v-model="reason" required :disabled="busy">
          <option value="">사유 선택</option>
          <option v-for="(label, code) in reportReasons" :key="code" :value="code">{{ label }}</option>
        </select>
      </label>
      <label>추가 설명 (선택)
        <textarea v-model="description" rows="3" maxlength="500" :disabled="busy"
          placeholder="문제가 있는 공고 부분을 적어 주세요. 연락처나 개인정보는 가려 주세요." />
      </label>
      <p v-if="error" class="error" role="alert">{{ error }}</p>
      <button type="submit" :disabled="busy || !reason">{{ busy ? '접수 중…' : '신고 접수' }}</button>
    </form>
  </details>
</template>

<style scoped>
.posting-report { margin-bottom: 12px; }
summary { cursor: pointer; }
form { margin-top: 12px; max-width: 36rem; }
button { justify-self: start; }
</style>

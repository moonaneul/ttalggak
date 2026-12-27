<script setup lang="ts">
import { computed, ref } from 'vue'
import { errorMessage } from './policy-api'
import { reportPosting, reportMember, reportReasons, type ReportReason } from './report-api'

const props = defineProps<{ postingId?: string; revisionId?: string; memberId?: string }>()
const label = computed(() => props.memberId ? '회원' : '공고')
const reason = ref<ReportReason | ''>('')
const description = ref('')
const evidenceUrl = ref('')
const busy = ref(false)
const receipt = ref('')
const error = ref('')
let attempt: { body: string; key: string } | undefined

async function submit() {
  if (busy.value || !reason.value || receipt.value) return
  const detail = description.value.trim()
  const evidence = evidenceUrl.value.trim() || undefined
  const body = JSON.stringify([props.memberId, props.postingId, props.revisionId, reason.value, detail, evidence])
  if (attempt?.body !== body) attempt = { body, key: crypto.randomUUID() }
  busy.value = true
  error.value = ''
  try {
    const result = props.memberId
      ? await reportMember(props.memberId, reason.value, detail, attempt.key, evidence)
      : await reportPosting(props.postingId!, props.revisionId!, reason.value, detail, attempt.key, evidence)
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
    <summary>{{ label }} 신고</summary>
    <p v-if="receipt" role="status">{{ label }} 신고가 접수됐어요. 접수 번호 {{ receipt }}</p>
    <form v-else class="fields" @submit.prevent="submit">
      <label>신고 사유
        <select v-model="reason" required :disabled="busy">
          <option value="">사유 선택</option>
          <option v-for="(label, code) in reportReasons" :key="code" :value="code">{{ label }}</option>
        </select>
      </label>
      <label>추가 설명 (선택)
        <textarea v-model="description" rows="3" maxlength="500" :disabled="busy"
          placeholder="신고 내용을 구체적으로 적어 주세요. 연락처나 개인정보는 가려 주세요." />
      </label>
      <label>증빙 링크 (선택)<input v-model="evidenceUrl" type="url" maxlength="1000" :disabled="busy" /></label>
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

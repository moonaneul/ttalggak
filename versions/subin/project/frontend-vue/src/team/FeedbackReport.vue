<script setup lang="ts">
import { ref } from 'vue'

defineProps<{ busy: boolean }>()
const emit = defineEmits<{ report: [reason: string, evidenceUrl?: string] }>()
const reason = ref('')
const evidenceUrl = ref('')
</script>

<template>
  <details>
    <summary>후기 신고</summary>
    <label>신고 사유
      <select v-model="reason" :disabled="busy">
        <option value="">사유 선택</option>
        <option value="PRIVACY">개인정보 노출</option>
        <option value="ABUSE">비방 또는 욕설</option>
        <option value="SPAM">광고 또는 도배</option>
        <option value="OTHER">기타</option>
      </select>
    </label>
    <label>증빙 링크 (선택)<input v-model="evidenceUrl" type="url" maxlength="1000" :disabled="busy" /></label>
    <p>신고하면 공개 프로필과 받은 후기에서 숨겨지고 관리자 신고 목록에 접수돼요.</p>
    <button type="button" :disabled="busy || !reason" @click="emit('report', reason, evidenceUrl.trim() || undefined)">신고하고 숨기기</button>
  </details>
</template>

<style scoped>
summary { cursor: pointer; margin: 12px 0; }
select { box-sizing: border-box; width: 100%; padding: 10px; margin-top: 6px; font: inherit; border: 1px solid var(--border); border-radius: 8px; }
</style>

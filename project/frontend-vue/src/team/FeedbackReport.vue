<script setup lang="ts">
import { ref } from 'vue'

defineProps<{ busy: boolean }>()
const emit = defineEmits<{ report: [reason: string] }>()
const reason = ref('')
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
    <p>신고하면 공개 프로필과 받은 후기에서 숨겨져요. 시연 중에는 운영자에게 전송되지 않아요.</p>
    <button type="button" :disabled="busy || !reason" @click="emit('report', reason)">신고하고 숨기기</button>
  </details>
</template>

<style scoped>
summary { cursor: pointer; margin: 12px 0; }
select { box-sizing: border-box; width: 100%; padding: 10px; margin-top: 6px; font: inherit; border: 1px solid var(--border); border-radius: 8px; }
</style>

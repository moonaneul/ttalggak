<script setup lang="ts">
defineProps<{ provider: 'kakao' | 'naver' }>()
</script>
<template>
  <svg viewBox="0 0 28 28" width="28" height="28" aria-hidden="true" class="provider-icon">
    <rect width="28" height="28" rx="7" :fill="provider === 'kakao' ? '#fee500' : '#03b75a'"/>
    <path v-if="provider === 'kakao'" fill="#281e1e" d="M14 6C8.7 6 5 9.2 5 13c0 2.5 1.7 4.8 4.4 6l-1 3.4q-.2.8.6.3l4.4-2.8h.6c5.3 0 9-3 9-6.9s-3.7-7-9-7"/>
    <path v-else fill="white" d="M7 7h4.8l4.4 6.6V7H21v14h-4.8l-4.4-6.6V21H7z"/>
  </svg>
</template>
<style scoped>.provider-icon { flex:none; vertical-align:middle; }</style>
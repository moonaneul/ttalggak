<script setup lang="ts">
import { displayText } from "./display-label"
import { ref } from 'vue'
defineProps<{ title: string }>()
const dialog = ref<HTMLDialogElement>()
</script>

<template>
  <button class="policy-link" type="button" @click="dialog?.showModal()">{{ displayText(title) }}</button>
  <dialog ref="dialog" class="modal" :aria-label="title">
    <h2>{{ displayText(title) }}</h2>
    <div class="notice-text"><slot /></div>
    <div class="center-buttons"><button type="button" @click="dialog?.close()">닫기</button></div>
  </dialog>
</template>

<style scoped>
.notice-text { white-space:pre-line; line-height:1.7; margin-top:14px; overflow-wrap:anywhere; }
</style>

<script setup lang="ts">
import { displayText } from "./display-label"
import { ref, useId } from 'vue'
defineProps<{ title: string; content: string; consent: string }>()
const agreed = defineModel<boolean>({required:true})
const dialog = ref<HTMLDialogElement>()
const heading = useId()
const checkbox = useId()
</script>

<template>
  <div class="policy-text">
    <input :id="checkbox" v-model="agreed" type="checkbox" required :aria-label="consent">
    <span><button type="button" class="policy-link" :aria-label="title + ' 전문 보기'" aria-haspopup="dialog"
      @click="dialog?.showModal()">{{ displayText(title) }}</button><label :for="checkbox">에 동의합니다.</label></span>
    <dialog ref="dialog" class="modal" :aria-labelledby="heading">
      <h2 :id="heading">{{ displayText(title) }}</h2>
      <p tabindex="0">{{ content }}</p>
      <button type="button" autofocus @click="dialog?.close()">닫기</button>
    </dialog>
  </div>
</template>

<style scoped>
.team-app .policy-text { display:flex; gap:9px; align-items:baseline; font-size:14px; line-height:1.7; word-break:keep-all; }
.team-app .policy-text input { flex:none; align-self:flex-start; margin:4px 0 0; }
.team-app .policy-text label { display:inline; font:inherit; cursor:pointer; margin:0; }
.team-app .policy-text .policy-link { display:inline; padding:0; border:0; background:transparent; min-height:0; font:inherit; font-weight:650; text-decoration:underline; text-underline-offset:4px; }
.team-app .policy-text .modal h2 { font-size:21px; margin:0 0 16px; }
.team-app .policy-text .modal p { max-height:55dvh; color:var(--ink); margin:0 0 18px; }
</style>

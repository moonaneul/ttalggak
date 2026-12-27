<script setup lang="ts">
import { ref, watch } from 'vue'
const open = defineModel<boolean>({ default: false })
const dialog = ref<HTMLDialogElement>()
watch(open, value => { if (value) dialog.value?.showModal(); else dialog.value?.close() }, { flush: 'post' })
</script>
<template>
  <dialog ref="dialog" class="modal" aria-labelledby="save-notice-title" @close="open = false" @cancel="open = false">
    <h2 id="save-notice-title">저장되었습니다</h2>
    <p>작성한 내용을 저장했어요.</p>
    <button type="button" class="primary" autofocus @click="open = false">확인</button>
  </dialog>
</template>

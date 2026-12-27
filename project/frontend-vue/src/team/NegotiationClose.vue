<script setup lang="ts">
import HelpTip from './HelpTip.vue'
import { ref } from 'vue'
import { closeNegotiation, errorMessage, type NegotiationResult } from './policy-api'

const props = defineProps<{ workspace: string; epoch: number; direct: boolean; disabled: boolean }>()
const emit = defineEmits<{ closed: [result: NegotiationResult] }>()
const dialog = ref<HTMLDialogElement>()
const reason = ref('')
const error = ref('')
const sending = ref(false)
let retry: { input: string; key: string } | undefined

function reset() {
  reason.value = error.value = ''
  retry = undefined
}

async function confirmClose() {
  const text = reason.value.trim()
  if (!text || sending.value || props.disabled) return
  const input = JSON.stringify([props.workspace, props.epoch, text])
  if (retry?.input !== input) retry = { input, key: crypto.randomUUID() }
  sending.value = true
  error.value = ''
  try {
    const result = await closeNegotiation(props.workspace, props.epoch, text, retry.key)
    dialog.value?.close()
    emit('closed', result)
  } catch (e) {
    error.value = errorMessage(e)
  } finally {
    sending.value = false
  }
}
</script>

<template>
  <button type="button" :disabled="disabled || sending" @click="dialog?.showModal()">계약 협의 종료</button>
  <dialog ref="dialog" aria-label="계약 협의 종료" @close="reset" @cancel="sending && $event.preventDefault()">
    <form @submit.prevent="confirmClose">
      <h2><HelpTip label="협의 종료"><template #anchor>계약 협의를 종료할까요?</template>상대방에게는 종료 사실만 알리고 사유는 공개하지 않아요.</HelpTip></h2>
      <p>계약안은 무효가 되며 복구할 수 없어요.</p>
      <p v-if="direct">의뢰인은 원래 초안으로 다시 초대할 수 있어요.</p>
      <p v-else>이번 지원은 종료돼요. 모집이 가능하면 공고를 다시 공개해요.</p>
      <label>종료 사유 (필수)
        <textarea v-model="reason" autofocus required maxlength="500" rows="4" />
      </label>
      <small>{{ reason.length }}/500</small>
      <p v-if="error" role="alert" class="account-error">{{ error }}</p>
      <div>
        <button type="button" :disabled="sending" @click="dialog?.close()">취소</button>
        <button class="confirm" type="submit" :disabled="disabled || sending || !reason.trim()">
          {{ sending ? '종료 중…' : '협의 종료하기' }}
        </button>
      </div>
    </form>
  </dialog>
</template>

<style scoped>
dialog { width: min(28rem, calc(100% - 2rem)); padding: 1.4rem; border: 0; border-radius: 1rem; color: inherit; }
dialog::backdrop { background: rgb(10 18 40 / 45%); }
form, label { display: grid; gap: .7rem; }
h2, p { margin: 0; }
textarea { width: 100%; box-sizing: border-box; padding: .65rem; font: inherit; resize: vertical; }
form div { display: flex; flex-wrap:wrap; justify-content:center; gap: .6rem; }
.confirm { background: #a22433; color: white; }
</style>

<script setup lang="ts">
import { computed, ref, useId } from 'vue'
const password = defineModel<string>({ required: true })
const confirm = defineModel<string>('confirm', { required: true })
const help = useId()
const feedback = useId()
const touched = ref(false)
const mismatch = computed(() => confirm.value.length > 0 && password.value !== confirm.value)
const showError = computed(() => mismatch.value && (touched.value || confirm.value.length >= password.value.length))
</script>

<template>
  <label>비밀번호
    <input v-model="password" type="password" autocomplete="new-password" minlength="12"
      maxlength="72" required :aria-describedby="help">
  </label>
  <small :id="help">12자 이상</small>
  <label>비밀번호 확인
    <input v-model="confirm" type="password" autocomplete="new-password" maxlength="72" required
      :aria-invalid="showError" :aria-describedby="feedback" @blur="touched = true">
  </label>
  <small :id="feedback" aria-live="polite" :class="{ error: showError }">
    {{ confirm && !mismatch ? '비밀번호가 일치해요.' : showError ? '비밀번호가 일치하지 않아요.' : '같은 비밀번호를 한 번 더 입력해 주세요.' }}
  </small>
</template>

<style scoped>
small { margin:0; color:var(--muted); }
small.error { color:#aa3328; }
</style>

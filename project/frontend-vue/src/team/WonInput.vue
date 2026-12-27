<script setup lang="ts">
import { ref, watch, watchEffect } from 'vue'

const props = withDefaults(defineProps<{ modelValue: number | null | ''; min?: number; max?: number }>(),
  { min: 1, max: 999999999999999 })
const emit = defineEmits<{ 'update:modelValue': [value: number | null] }>()
const input = ref<HTMLInputElement>()
function format(value: number | null | '') {
  return typeof value === 'number' ? value.toLocaleString('ko-KR') : ''
}
const text = ref(format(props.modelValue))
watch(() => props.modelValue, value => {
  if (value === null && text.value === '-') return
  text.value = format(value)
})
watchEffect(() => {
  const value = props.modelValue
  input.value?.setCustomValidity(text.value === '-' ? '금액을 입력해 주세요.' :
    typeof value === 'number' && (value < props.min || value > props.max)
      ? format(props.min) + '원부터 ' + format(props.max) + '원까지 입력해 주세요.' : '')
})
function change(e: Event) {
  const el = e.target as HTMLInputElement
  const raw = el.value.replaceAll(',', '')
  const pos = el.selectionStart ?? el.value.length
  const remaining = el.value.slice(pos).replaceAll(',', '').length
  if (!(props.min < 0 ? /^-?\d{0,15}$/ : /^\d{0,15}$/).test(raw)) {
    el.value = text.value
    return
  }
  const value = raw === '' || raw === '-' ? null : Number(raw)
  text.value = raw === '-' ? raw : format(value)
  el.value = text.value
  let caret = el.value.length
  for (let i = remaining; i > 0 && caret > 0;) {
    if (el.value[--caret] !== ',') i--
  }
  el.setSelectionRange(caret, caret)
  emit('update:modelValue', value)
}
function skipSeparator(e: KeyboardEvent) {
  const el = e.target as HTMLInputElement
  const pos = el.selectionStart
  if (pos === null || pos !== el.selectionEnd) return
  if (e.key === 'Backspace' && el.value[pos - 1] === ',') el.setSelectionRange(pos - 1, pos - 1)
  if (e.key === 'Delete' && el.value[pos] === ',') el.setSelectionRange(pos + 1, pos + 1)
}
</script>

<template>
  <input ref="input" type="text" :inputmode="min < 0 ? 'text' : 'numeric'" autocomplete="off"
    :value="text" required @input="change" @keydown="skipSeparator">
</template>

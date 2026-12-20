<script setup lang="ts">
import { computed, ref, useId, watch, watchEffect } from 'vue'

const props = defineProps<{ label: string; limit: number; rows?: number; placeholder?: string; required?: boolean; autoGrow?: boolean }>()
const value = defineModel<string>({ required: true })
const field = ref<HTMLInputElement | HTMLTextAreaElement>()
const hint = useId()
const attempted = ref(false)
const target = computed(() => {
  const label = props.label.trim().normalize('NFC')
  const last = label.charCodeAt(label.length - 1)
  // Each modern Hangul syllable has 28 final-consonant forms, starting with no final.
  if (last >= 0xac00 && last <= 0xd7a3) return label + ((last - 0xac00) % 28 ? '을' : '를')
  if (/[?？]$/u.test(label)) return '‘' + label + '’에 대한 답변을'
  // A number or acronym can be pronounced in several ways.
  return '‘' + label + '’에 들어갈 내용을'
})
// The Java DTO limits use UTF-16 code units. Native maxlength silently truncates
// pasted requests, which would make the shortened version appear to be valid.
const problem = computed(() => {
  const text = value.value ?? ''
  if (text.length > props.limit)
    return target.value + ' ' + props.limit + '자 이내로 줄여 주세요. 현재 ' + text.length + '자예요.'
  if (props.required && !text.trim()) return target.value + ' 입력해 주세요.'
  return ''
})
const showError = computed(() => !!problem.value && (attempted.value || !!value.value))
watchEffect(() => field.value?.setCustomValidity(problem.value), { flush: 'post' })
watchEffect(onCleanup => {
  const el = field.value
  if (!props.autoGrow || !(el instanceof HTMLTextAreaElement)) return
  let frame = 0
  let width = 0
  const schedule = () => {
    if (frame) return
    frame = requestAnimationFrame(() => {
      frame = 0
      // Restore the native rows before measuring. scrollHeight excludes the border.
      el.style.minHeight = ''
      if (el.scrollHeight > el.clientHeight)
        el.style.minHeight = `${el.scrollHeight + el.offsetHeight - el.clientHeight}px`
    })
  }
  const observer = new ResizeObserver(([entry]) => {
    if (width === entry.contentRect.width) return
    width = entry.contentRect.width
    schedule()
  })
  observer.observe(el)
  // Reopening or deleting a row can replace the model without a native input event.
  const stop = watch(value, schedule, { immediate: true })
  el.addEventListener('input', schedule)
  document.fonts.addEventListener('loadingdone', schedule)
  onCleanup(() => {
    stop()
    observer.disconnect()
    el.removeEventListener('input', schedule)
    document.fonts.removeEventListener('loadingdone', schedule)
    cancelAnimationFrame(frame)
  })
}, { flush: 'post' })
defineExpose({ focus: () => field.value?.focus() })
</script>

<template>
  <label>{{ label }}
    <slot />
    <textarea v-if="rows" ref="field" v-model="value" :rows="rows" :placeholder="placeholder" :required="required"
      :aria-invalid="showError" :aria-describedby="showError ? hint : undefined" @invalid="attempted = true"></textarea>
    <input v-else ref="field" v-model="value" :placeholder="placeholder" :required="required"
      :aria-invalid="showError" :aria-describedby="showError ? hint : undefined" @invalid="attempted = true">
  </label>
  <small v-if="showError" :id="hint" role="alert" class="error">{{ problem }}</small>
</template>

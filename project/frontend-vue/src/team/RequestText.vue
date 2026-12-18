<script setup lang="ts">
import { computed, ref, useId, watchEffect } from 'vue'

const props = defineProps<{ label: string; limit: number; rows?: number; placeholder?: string; required?: boolean }>()
const value = defineModel<string>({ required: true })
const field = ref<HTMLInputElement | HTMLTextAreaElement>()
const hint = useId()
const attempted = ref(false)
// The Java DTO limits use UTF-16 code units. Native maxlength silently truncates
// pasted requests, which would make the shortened version appear to be valid.
const problem = computed(() => {
  const text = value.value ?? ''
  if (text.length > props.limit)
    return props.label + ' 항목을 ' + props.limit + '자 이내로 줄여 주세요. 현재 ' + text.length + '자예요.'
  if (props.required && !text.trim()) return props.label + ' 항목을 입력해 주세요.'
  return ''
})
const showError = computed(() => !!problem.value && (attempted.value || !!value.value))
watchEffect(() => field.value?.setCustomValidity(problem.value), { flush: 'post' })
defineExpose({ focus: () => field.value?.focus() })
</script>

<template>
  <label>{{ label }}
    <textarea v-if="rows" ref="field" v-model="value" :rows="rows" :placeholder="placeholder" :required="required"
      :aria-invalid="showError" :aria-describedby="showError ? hint : undefined" @invalid="attempted = true"></textarea>
    <input v-else ref="field" v-model="value" :placeholder="placeholder" :required="required"
      :aria-invalid="showError" :aria-describedby="showError ? hint : undefined" @invalid="attempted = true">
  </label>
  <small v-if="showError" :id="hint" role="alert" class="error">{{ problem }}</small>
</template>

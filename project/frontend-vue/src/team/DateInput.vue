<script setup lang="ts">
import { CalendarDays } from 'lucide-vue-next'
import DatePickerDialog from './DatePickerDialog.vue'
import { computed, ref, watch, useAttrs, onMounted } from 'vue'
defineOptions({ inheritAttrs: false })
const props = withDefaults(defineProps<{ modelValue: string | null; type?: string; min?: string; max?: string; required?: boolean; confirmPicker?: boolean }>(), { type: 'date' })
const emit = defineEmits<{ 'update:modelValue': [value: string] }>()
const attrs = useAttrs()
const input = ref<HTMLInputElement>()
const picker = ref<HTMLInputElement>()
const calendar = ref<InstanceType<typeof DatePickerDialog>>()
function openCalendar(event: MouseEvent) {
  if (props.confirmPicker) {
    calendar.value?.open(event.currentTarget as HTMLElement, picker.value?.value ?? '')
    return
  }
  openNativeCalendar()
}
const timed = computed(() => props.type === 'datetime-local')
const text = ref('')
watch(() => props.modelValue, value => { text.value = (value ?? '').replace('T', ' ') }, { immediate: true })
function validate() {
  const value = text.value.replace(' ', 'T')
  const native = picker.value
  if (!native || !input.value) return
  native.value = value
  input.value.setCustomValidity(value && (!native.value || !native.validity.valid) ? '올바른 날짜와 시간을 입력해 주세요.' : '')
}
onMounted(validate)
watch([text, () => props.min, () => props.max], validate, { flush: 'post' })
function edit(event: Event) {
  const node = event.target as HTMLInputElement
  const previous = text.value
  let value = node.value
  // Insert the next separator only while typing forward; backspace remains natural.
  if (value.length > previous.length && /^\d+$/.test(value.replace(/[- :]/g, ''))) {
    if (value.length === 4 || value.length === 7) value += '-'
    else if (timed.value && value.length === 10) value += ' '
    else if (timed.value && value.length === 13) value += ':'
  }
  text.value = value
  node.value = value
  emit('update:modelValue', value.replace(' ', 'T'))
}
function pick(value: string) {
  text.value = value.replace('T', ' ')
  emit('update:modelValue', value)
}
function openNativeCalendar() {
  const native = picker.value
  if (!native) return
  if (typeof native.showPicker === 'function') native.showPicker()
  else native.click()
}
</script>
<template>
  <span class="date-entry">
    <input ref="input" v-bind="attrs" type="text" inputmode="numeric" :value="text" :required="required" :maxlength="timed ? 16 : 10"
      :placeholder="timed ? 'YYYY-MM-DD HH:mm' : 'YYYY-MM-DD'" :pattern="timed ? '\\d{4}-\\d{2}-\\d{2} \\d{2}:\\d{2}' : '\\d{4}-\\d{2}-\\d{2}'" @input="edit">
    <button type="button" aria-label="달력에서 날짜 선택" :aria-haspopup="confirmPicker ? 'dialog' : undefined" @click="openCalendar"><CalendarDays :size="18" aria-hidden="true" /></button>
    <input ref="picker" :hidden="confirmPicker" :class="{ 'calendar-anchor': !confirmPicker }" aria-hidden="true" tabindex="-1"
      :type="type" :min="min" :max="max ?? (timed ? '9999-12-31T23:59' : '9999-12-31')" @change="pick(($event.target as HTMLInputElement).value)">
    <DatePickerDialog v-if="confirmPicker" ref="calendar" :timed="timed" :min="min" :max="max" @confirm="pick" />
  </span>
</template>
<style scoped>
.date-entry { position:relative; display:flex; align-items:center; gap:6px; min-width:0; width:100%; }
.date-entry > input[type=text] { width:100%; min-width:0; }
/* Native calendars position themselves from the input's rendered rectangle. */
.team-app .date-entry > input.calendar-anchor {
  position:absolute; inset:0; width:100%; height:100%; min-width:0; min-height:0;
  margin:0; padding:0; border:0; opacity:0; pointer-events:none;
}
.date-entry > button { flex:none; padding:6px 10px; }
</style>

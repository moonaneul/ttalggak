<script setup lang="ts">
import { computed, ref, useId, watch } from 'vue'
import { CalendarDays } from 'lucide-vue-next'
import CompletionCalendar from './CompletionCalendar.vue'

const props = defineProps<{ modelValue: string | null; label: string; required?: boolean }>()
const emit = defineEmits<{ 'update:modelValue': [value: string] }>()
const id = useId()
const names = ['연도', '월', '일']
const limits = [4, 2, 2]
const inputs = ref<HTMLInputElement[]>([])
const parts = ref(['', '', ''])
const calendar = ref<InstanceType<typeof CompletionCalendar>>()
const touched = ref(false)
const pad = (n: string) => n.padStart(2, '0')
const filled = computed(() => parts.value.some(Boolean))
const message = computed(() => {
  if (!props.required && !filled.value) return ''
  const [year, month, day] = parts.value.map(Number)
  if (year < 1000 || year > 9999) return '연도는 네 자리로 입력해 주세요.'
  if (month < 1 || month > 12) return '월은 1부터 12까지 입력해 주세요.'
  const last = new Date(year, month, 0).getDate()
  if (day < 1 || day > last) return year + '년 ' + month + '월은 1일부터 ' + last + '일까지예요.'
  return ''
})
const date = computed(() => {
  const [y, m, d] = parts.value
  return !message.value && filled.value ? [y, pad(m), pad(d)].join('-') : ''
})

watch(() => props.modelValue, value => {
  if ((value ?? '') === date.value) return
  parts.value = value ? value.split('-') : ['', '', '']
  touched.value = false
}, { immediate: true })
watch([message, inputs], () => {
  inputs.value.forEach((el, i) => el.setCustomValidity(message.value && i === invalidField() ? message.value : ''))
}, { flush: 'post', deep: true })

function invalidField() {
  if (Number(parts.value[0]) < 1000) return 0
  if (!Number(parts.value[1]) || Number(parts.value[1]) > 12) return 1
  return 2
}
function choose(value: string) {
  parts.value = value ? value.split('-') : ['', '', '']
  touched.value = false
  emit('update:modelValue', value)
}
function input(event: Event, i: number) {
  const el = event.target as HTMLInputElement
  const digits = el.value.replace(/\D/g, '').slice(0, limits[i])
  if (el.value !== digits) el.value = digits
  parts.value[i] = digits
  emit('update:modelValue', date.value)
  const complete = digits.length === limits[i]
  if (complete && i < 2 && invalidField() > i) {
    inputs.value[i + 1].focus()
    inputs.value[i + 1].select()
  }
  touched.value = complete && !!message.value && invalidField() <= i
}
function leave(event: FocusEvent) {
  if (!(event.currentTarget as HTMLElement).contains(event.relatedTarget as Node | null)) touched.value = filled.value
}
function blur(i: number) {
  if (i && parts.value[i]) parts.value[i] = pad(parts.value[i])
}
function back(event: KeyboardEvent, i: number) {
  if (i === 0 || parts.value[i]) return
  event.preventDefault()
  const previous = inputs.value[i - 1]
  previous.focus()
  previous.setSelectionRange(previous.value.length, previous.value.length)
}
function paste(event: ClipboardEvent) {
  const match = event.clipboardData?.getData('text/plain').trim().match(/^(\d{4})[-./]?(\d{1,2})[-./]?(\d{1,2})$/)
  if (!match) return
  event.preventDefault()
  parts.value = [match[1], pad(match[2]), pad(match[3])]
  touched.value = true
  emit('update:modelValue', date.value)
  inputs.value[invalidField()]?.focus()
}
</script>

<template>
  <div class="completion" role="group" :aria-labelledby="id" @focusout="leave">
    <span :id="id">{{ label }}</span>
    <div class="date-row">
      <template v-for="(name, i) in names" :key="name">
        <input ref="inputs" type="text" inputmode="numeric" autocomplete="off"
          :aria-label="label + ' ' + name" :placeholder="['YYYY','MM','DD'][i]"
          :maxlength="limits[i]" :value="parts[i]" :required="required || filled"
          :aria-invalid="touched && !!message && invalidField() === i" :aria-describedby="id + '-error'"
          @input="input($event, i)" @blur="blur(i)" @keydown.backspace="back($event, i)"
          @paste="paste" @invalid="touched = true">
        <span aria-hidden="true">{{ i === 0 ? '년' : name }}</span>
      </template>
      <button type="button" :aria-label="label + ' 달력 열기'" aria-haspopup="dialog"
        @click="calendar?.open(parts)"><CalendarDays :size="19" aria-hidden="true" /></button>
    </div>
    <small :id="id + '-error'" aria-live="polite" v-show="touched && message">{{ message }}</small>
    <CompletionCalendar ref="calendar" :label="label" :value="date" @choose="choose" />
  </div>
</template>

<style scoped>
.completion { display:grid; gap:7px; min-width:0; font-weight:600; font-size:14px; }
.date-row { display:grid; grid-template-columns:minmax(52px,1.45fr) auto minmax(44px,1fr) auto minmax(44px,1fr) auto 44px; align-items:center; gap:4px; max-width:366px; }
.date-row span { color:var(--muted); font-weight:500; }
.team-app .date-row input { min-width:0; width:100%; padding:10px 2px; text-align:center; font-variant-numeric:tabular-nums; font-size:16px; }
.team-app .date-row button { padding:0; min-height:42px; min-width:0; display:grid; place-items:center; }
.team-app .app-content .date-row input[aria-invalid=true] { border-color:var(--red-text); }
.completion small { color:var(--red-text); font-weight:500; }
</style>

<script setup lang="ts">
import { computed, nextTick, ref } from 'vue'
import { ChevronLeft, ChevronRight, X } from 'lucide-vue-next'

const props = defineProps<{ label: string; value: string }>()
const emit = defineEmits<{ choose: [value: string] }>()
const dialog = ref<HTMLDialogElement>()
// Calendar days are civil dates. Never parse a YYYY-MM-DD value as a UTC instant.
const seoul = new Intl.DateTimeFormat('sv-SE', { timeZone: 'Asia/Seoul' })
function todayInSeoul() {
  const [y, m, d] = seoul.format(new Date()).split('-').map(Number)
  return new Date(y, m - 1, d)
}
const today = ref(todayInSeoul())
const year = ref(today.value.getFullYear())
const month = ref(today.value.getMonth() + 1)
const first = computed(() => new Date(year.value, month.value - 1, 1).getDay())
const count = computed(() => new Date(year.value, month.value, 0).getDate())
const pad = (n: number) => String(n).padStart(2, '0')
const iso = (day: number) => [year.value, pad(month.value), pad(day)].join('-')
const now = computed(() => [today.value.getFullYear(), pad(today.value.getMonth() + 1), pad(today.value.getDate())].join('-'))
const heading = computed(() => year.value + '년 ' + month.value + '월')
function focusDay(day: number) {
  nextTick(() => dialog.value?.querySelector<HTMLButtonElement>('[data-day="' + day + '"]')?.focus())
}
function open(parts: string[]) {
  const [y, m, d] = parts.map(Number)
  today.value = todayInSeoul()
  year.value = y >= 1000 && y <= 9999 ? y : today.value.getFullYear()
  month.value = m >= 1 && m <= 12 ? m : today.value.getMonth() + 1
  dialog.value?.showModal()
  const sameMonth = iso(1).slice(0, 7) === now.value.slice(0, 7)
  focusDay(d >= 1 && d <= count.value ? d : sameMonth ? today.value.getDate() : 1)
}
function navigate(delta: number, day = 1) {
  const target = new Date(year.value, month.value - 1 + delta, day)
  if (target.getFullYear() < 1000 || target.getFullYear() > 9999) return
  year.value = target.getFullYear()
  month.value = target.getMonth() + 1
  if (!delta) focusDay(target.getDate())
}
function choose(value: string) {
  emit('choose', value)
  dialog.value?.close()
}
defineExpose({ open })
</script>

<template>
  <dialog ref="dialog" class="calendar" :aria-label="props.label + ' 선택'">
    <div class="cal-head">
      <button type="button" aria-label="이전 달" :disabled="year === 1000 && month === 1" @click="navigate(-1)"><ChevronLeft :size="19" /></button>
      <strong aria-live="polite">{{ heading }}</strong>
      <button type="button" aria-label="다음 달" :disabled="year === 9999 && month === 12" @click="navigate(1)"><ChevronRight :size="19" /></button>
      <button type="button" aria-label="달력 닫기" @click="dialog?.close()"><X :size="18" /></button>
    </div>
    <div class="cal-days">
      <span v-for="name in '일월화수목금토'" :key="name" aria-hidden="true">{{ name }}</span>
      <button v-for="day in count" :key="day" type="button" :data-day="day"
        :style="day === 1 ? { gridColumnStart: first + 1 } : undefined"
        :aria-label="heading + ' ' + day + '일'" :aria-pressed="iso(day) === value"
        :aria-current="iso(day) === now ? 'date' : undefined"
        @keydown.left.prevent="navigate(0, day - 1)" @keydown.right.prevent="navigate(0, day + 1)"
        @keydown.up.prevent="navigate(0, day - 7)" @keydown.down.prevent="navigate(0, day + 7)"
        @click="choose(iso(day))">{{ day }}</button>
    </div>
    <div class="cal-foot">
      <button type="button" @click="choose('')">지우기</button>
      <button type="button" @click="choose(now)">오늘</button>
    </div>
  </dialog>
</template>

<style scoped>
.calendar { width:min(350px, calc(100vw - 24px)); max-width:none; max-height:calc(100dvh - 24px); margin:auto; padding:14px; border:1px solid var(--border); border-radius:16px; box-shadow:0 14px 48px #15244430; color:var(--ink); background:var(--paper); }
.calendar::backdrop { background:#12203a55; }
.cal-head, .cal-days { display:grid; align-items:center; text-align:center; }
.cal-head { grid-template-columns:44px 1fr 44px 44px; font-size:17px; }
.cal-days { grid-template-columns:repeat(7, minmax(0, 1fr)); gap:2px; margin:10px 0; font-variant-numeric:tabular-nums; }
.cal-days span { padding:5px 0; font-size:13px; color:var(--muted); }
.cal-days span:first-child { color:var(--red-text); }
.cal-days span:last-of-type { color:var(--primary); }
.cal-foot { display:flex; padding-top:8px; justify-content:space-between; border-top:1px solid var(--border); }
.team-app .calendar button { display:grid; place-items:center; min-width:0; padding:0; border:0; color:inherit; font-size:15px; font-weight:500; background:transparent; }
.team-app #team-content .calendar .cal-days button { min-width:0; width:100%; }
.team-app .calendar .cal-foot button { padding-inline:12px; color:var(--primary); font-weight:650; }
.team-app .calendar button:hover { background:var(--soft); }
.team-app .calendar button[aria-current=date] { box-shadow:inset 0 0 0 1px var(--primary); }
.team-app .calendar button[aria-pressed=true] { background:var(--primary); color:white; font-weight:700; }
.team-app .calendar button:focus-visible { outline-offset:-2px; outline:2px solid var(--primary); }
</style>

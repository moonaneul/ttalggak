<script setup lang="ts">
import { computed, nextTick, onUnmounted, ref } from 'vue'
const props = defineProps<{ timed: boolean; min?: string; max?: string }>()
const emit = defineEmits<{ confirm: [value:string] }>()
const panel = ref<HTMLDialogElement>()
let anchor: HTMLElement | undefined
const pad = (n:number) => String(n).padStart(2,'0')
const iso = (date:Date) => [String(date.getFullYear()).padStart(4,'0'),pad(date.getMonth()+1),pad(date.getDate())].join('-')
const month = ref(new Date())
const selected = ref('')
const hour = ref(0)
const minute = ref(0)
const prefix = computed(() => iso(month.value).slice(0,7))
const value = computed(() => selected.value + (props.timed ? 'T'+pad(hour.value)+':'+pad(minute.value) : ''))
const invalid = computed(() => !!((props.min && value.value < props.min) || (props.max && value.value > props.max)))
const days = computed(() => new Date(month.value.getFullYear(), month.value.getMonth()+1, 0).getDate())
function blocked(day:string) {
  return !!((props.min && day < props.min.slice(0,10)) || (props.max && day > props.max.slice(0,10)))
}
function position() {
  const dialog = panel.value
  if (!dialog?.open || !anchor) return
  const r = anchor.getBoundingClientRect()
  const h = dialog.offsetHeight
  const y = r.bottom + 8 + h <= innerHeight ? r.bottom + 8 : r.top - h - 8
  dialog.style.top = Math.max(8, Math.min(innerHeight-h-8, y))+'px'
  dialog.style.left = Math.max(8, Math.min(r.right-dialog.offsetWidth,innerWidth-dialog.offsetWidth-8))+'px'
}
function move(n:number) {
  const d = new Date(month.value)
  d.setMonth(d.getMonth()+n)
  if (d.getFullYear() < 100 || d.getFullYear() > 9999) return
  month.value = d
  void nextTick(position)
}
function cleanup() {
  window.removeEventListener('resize',position)
  window.removeEventListener('scroll',position,true)
}
onUnmounted(cleanup)
async function open(button:HTMLElement, current:string) {
  anchor = button
  const now = new Date()
  const start = current || (blocked(iso(now)) ? (props.min && iso(now)<props.min ? props.min : props.max) : '')
  selected.value = start?.slice(0,10) || iso(now)
  const d = new Date(selected.value+'T12:00:00')
  d.setDate(1)
  month.value = d
  hour.value = Number(start?.slice(11,13) || now.getHours())
  minute.value = Number(start?.slice(14,16) || now.getMinutes())
  await nextTick()
  panel.value?.showModal()
  position()
  panel.value?.querySelector<HTMLButtonElement>('[aria-pressed=true]')?.focus({preventScroll:true})
  window.addEventListener('resize',position)
  window.addEventListener('scroll',position,true)
}
function confirm() {
  if (invalid.value || !panel.value?.open) return
  emit('confirm',value.value)
  panel.value.close()
}
defineExpose({open})
</script>
<template>
  <Teleport to="body">
    <dialog ref="panel" class="calendar-box" aria-label="날짜 선택" @close="cleanup" @click.self="panel?.close()">
      <div class="inside">
        <header>
          <button type="button" aria-label="이전 달" @click="move(-1)">‹</button>
          <strong aria-live="polite">{{ month.getFullYear() }}년 {{ month.getMonth()+1 }}월</strong>
          <button type="button" aria-label="다음 달" @click="move(1)">›</button>
        </header>
        <div class="dates">
          <small v-for="name in '일월화수목금토'" :key="name">{{ name }}</small>
          <span v-for="n in month.getDay()" :key="'gap'+n"></span>
          <button v-for="day in days" :key="day" type="button" :aria-label="prefix+'-'+pad(day)"
            :aria-pressed="selected === prefix+'-'+pad(day)" :disabled="blocked(prefix+'-'+pad(day))"
            @click="selected=prefix+'-'+pad(day)">{{ day }}</button>
        </div>
        <div class="time" @keydown.enter.prevent="confirm">
          <strong>{{ selected }}</strong>
          <template v-if="timed">
            <select v-model.number="hour" aria-label="시"><option v-for="h in 24" :key="h" :value="h-1">{{ pad(h-1) }}시</option></select>
            <select v-model.number="minute" aria-label="분"><option v-for="m in 60" :key="m" :value="m-1">{{ pad(m-1) }}분</option></select>
          </template>
        </div>
        <small v-if="invalid" role="alert">선택할 수 있는 범위를 벗어났어요.</small>
        <footer>
          <button type="button" @click="panel?.close()">취소</button>
          <button type="button" class="ok" :disabled="invalid" @click="confirm">확인</button>
        </footer>
      </div>
    </dialog>
  </Teleport>
</template>
<style scoped>
.calendar-box { position:fixed; inset:auto; margin:0; padding:0; box-sizing:border-box; width:min(340px,calc(100vw - 16px)); max-height:calc(100dvh - 16px); overflow:auto; color:#21272d; background:white; border:1px solid #dedede; border-radius:14px; box-shadow:0 8px 35px #12213028; font:15px/1.5 system-ui,sans-serif; }
.calendar-box::backdrop { background:#1111; }
.inside { padding:14px; }
header,footer,.time { display:flex; align-items:center; justify-content:space-between; gap:6px; }
.dates { display:grid; grid-template-columns:repeat(7,minmax(0,1fr)); gap:3px; text-align:center; margin:10px 0; }
button,select { cursor:pointer; font:inherit; border-radius:8px; background:white; color:inherit; min-height:36px; padding:3px 6px; border:1px solid #dedede; }
.dates button { border:0; }
button:hover { background:#eee; }
button:disabled { opacity:.35; cursor:default; }
header button { width:36px; font-size:20px; }
button[aria-pressed=true],.ok { background:#176953; color:white; }
.time { border-top:1px solid #eee; padding:12px 0; flex-wrap:wrap; }
footer button { flex:1; min-height:40px; }
</style>

<script setup lang="ts">
import { ref, onBeforeUnmount, useId } from 'vue'
import { CircleHelp } from 'lucide-vue-next'
defineProps<{ label: string; anchorOnly?: boolean }>()
const id = useId()
const trigger = ref<HTMLElement>()
const note = ref<HTMLElement>()
const visible = ref(false)
const touched = ref(false)
function hold() { clearTimeout(timer) }
let timer: ReturnType<typeof setTimeout>
function position() {
  const panel = note.value, anchor = trigger.value
  if (!panel || !anchor) return
  const box = anchor.getBoundingClientRect()
  const { offsetWidth: width, offsetHeight: height } = panel
  if (box.bottom <= 0 || box.top >= innerHeight) { close(); return }
  panel.style.left = Math.max(10, Math.min(innerWidth - width - 10, box.left + box.width / 2 - width / 2)) + 'px'
  const top = box.bottom + 14 + height <= innerHeight ? box.bottom + 6 : box.top - height - 6
  panel.style.top = Math.max(8, Math.min(innerHeight - height - 8, top)) + 'px'
}
function open() {
  clearTimeout(timer)
  if (visible.value || !note.value) return
  visible.value = true
  note.value.showPopover()
  window.addEventListener('resize',position)
  document.addEventListener('scroll',position,true)
  document.addEventListener('pointerdown',outside,true)
  document.addEventListener('keydown',escape,true)
  position()
}
function outside(e: Event) {
  if (!trigger.value?.contains(e.target as Node) && !note.value?.contains(e.target as Node)) close()
}
function escape(e: KeyboardEvent) {
  if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); close() }
}
function close() {
  clearTimeout(timer)
  visible.value = false
  note.value?.hidePopover()
  window.removeEventListener('resize',position)
  document.removeEventListener('scroll',position,true)
  document.removeEventListener('pointerdown',outside,true)
  document.removeEventListener('keydown',escape,true)
}
function delay() { hold(); timer = setTimeout(close,160) }
onBeforeUnmount(close)
</script>

<template>
  <span ref="trigger" class="hint-wrap" @focusin="open" @focusout="close"
    @pointerenter="e => { if (e.pointerType === 'mouse') open() }"
    @pointerleave="e => { if (e.pointerType === 'mouse') delay() }">
    <slot name="anchor" :id="id" />
    <button v-if="!anchorOnly" type="button" class="hint-button" :aria-label="label + ' 도움말'" :aria-describedby="id"
      :aria-expanded="visible" @pointerdown="e => touched = e.pointerType === 'touch' && visible" @click="e => e.detail && touched ? close() : open()"><CircleHelp :size="17" aria-hidden="true" /></button>
    <span ref="note" :id="id" popover="manual" class="hint-note" role="tooltip" @pointerenter="hold"><slot /></span>
  </span>
</template>

<style scoped>
.hint-wrap { display:inline-flex; align-items:center; vertical-align:middle; gap:3px; width:fit-content; max-width:100%; }
.team-app .hint-wrap button.hint-button { display:inline-flex; align-items:center; justify-content:center; margin:0; padding:0; min-height:28px; height:28px; width:28px; min-width:28px; color:#647184; background:transparent; border:0; border-radius:50%; }
.team-app .hint-wrap button.hint-button:is(:hover,:focus-visible,[aria-expanded=true]) { background:#e9eef6; color:#202d43; }
.team-app .hint-wrap .hint-note { position:fixed; inset:auto; margin:0; padding:11px 14px; width:max-content; max-width:min(300px,calc(100vw - 24px)); max-height:calc(100dvh - 16px); box-sizing:border-box; overflow:auto; font-family:system-ui,sans-serif; text-align:left; letter-spacing:normal; overflow-wrap:anywhere; }
@media(pointer:coarse) { .team-app .hint-wrap button.hint-button { min-height:36px; min-width:36px; } }
</style>

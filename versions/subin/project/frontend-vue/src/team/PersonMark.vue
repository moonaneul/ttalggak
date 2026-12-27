<script setup lang="ts">
import { computed } from 'vue'
import { UserRound } from 'lucide-vue-next'

const props = withDefaults(defineProps<{ name: string; size?: number }>(), { size: 44 })
const letters = computed(() => Array.from((props.name || '').trim().normalize('NFC')).filter(c => /[\p{L}\p{N}]/u.test(c)))
const initials = computed(() => {
  const chars = letters.value
  const pair = chars.length > 2 && /[가-힣]/.test(chars[0]) ? [chars[0], chars[chars.length - 1]] : chars.slice(0, 2)
  return Array.from(pair.join('').toUpperCase()).slice(0, 2).join('')
})
const tones = [
  ['#e4edff', '#1746a0'], ['#dcf3ec', '#145d50'], ['#f0eafa', '#673691'],
  ['#ffebdf', '#933c19'], ['#e4f2fa', '#095878'], ['#fae5ef', '#8a2953'],
]
const tone = computed(() => {
  const hash = letters.value.reduce((sum, letter) => (Math.imul(sum, 31) + letter.codePointAt(0)!) >>> 0, 0)
  return tones[hash % tones.length]
})
</script>

<template>
  <span class="person-mark" aria-hidden="true" :style="{
    width: size + 'px', height: size + 'px', backgroundColor: tone[0], color: tone[1],
    fontSize: Math.max(10, Math.round(size * (initials.length === 1 ? .45 : .34))) + 'px'
  }">
    <template v-if="initials">{{ initials }}</template>
    <UserRound v-else :size="Math.round(size * .52)" />
  </span>
</template>

<style scoped>
.person-mark {
  display: inline-grid; place-items: center; flex: none; border-radius: 50%;
  line-height: 1; letter-spacing: -.035em; font-weight: 700; white-space: nowrap;
  user-select: none; font-variant-numeric: tabular-nums; vertical-align: middle;
}
</style>

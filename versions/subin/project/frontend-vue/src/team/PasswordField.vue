<script setup lang="ts">
import { onMounted, onUnmounted, ref, watch } from 'vue'
import { Eye, EyeOff } from 'lucide-vue-next'

defineOptions({ inheritAttrs: false })
defineProps<{ label: string; fieldId: string }>()
const password = defineModel<string>({ required: true })
const visible = ref(false)
const field = ref<HTMLInputElement>()
function hide() { visible.value = false }
function hideOutside(event: FocusEvent) {
  if (!(event.currentTarget as HTMLElement).contains(event.relatedTarget as Node | null)) hide()
}
watch(password, value => { if (!value) hide() })
onMounted(() => window.addEventListener('blur', hide))
onUnmounted(() => window.removeEventListener('blur', hide))
defineExpose({ focus: () => field.value?.focus() })
</script>

<template>
  <div class="password-field" @focusout="hideOutside" @keydown.esc="hide">
    <label :for="fieldId">{{ label }}</label>
    <div class="password-box">
      <input v-bind="$attrs" :id="fieldId" ref="field" v-model="password"
        :type="visible ? 'text' : 'password'" spellcheck="false" autocapitalize="none" required>
      <button type="button" class="password-toggle" :aria-controls="fieldId" :aria-pressed="visible"
        :title="visible ? '비밀번호 숨기기' : '비밀번호 표시'" @click="visible = !visible">
        <EyeOff v-if="visible" :size="20" aria-hidden="true" />
        <Eye v-else :size="20" aria-hidden="true" />
        <span class="accessible-name">{{ label }} 표시</span>
      </button>
    </div>
  </div>
</template>

<style scoped>
.password-field { display: grid; gap: 8px; }
.password-box { position: relative; }
.password-field .password-box input { padding-right: 50px; min-height: 48px; font-size: 16px; }
.password-box button.password-toggle {
  position: absolute; right: 2px; top: 50%; transform: translateY(-50%);
  display: grid; place-items: center; padding: 0; width: 44px; height: 44px;
  border: 1px solid transparent; border-radius: 7px; background: transparent; color: var(--muted);
}
.password-box button.password-toggle[aria-pressed=true] { color: var(--blue-dark); background: var(--blue-light); }
.password-box button.password-toggle:focus-visible { outline-offset: -3px; }
.accessible-name { position: absolute; height: 1px; width: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
</style>

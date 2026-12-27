<script setup lang="ts">
import { useId } from 'vue'
import HelpTip from './HelpTip.vue'
import { defaultResponseHours } from './recommendations/matching-api'

defineProps<{ disabled: boolean; editing?: boolean }>()
const hours = defineModel<number | null>({ required: true })
const id = useId()
</script>

<template>
  <div class="response-hours">
    <HelpTip label="응답 기한">
      <template #anchor><label :for="id">응답 기한 (시간)</label></template>
      {{ editing ? '지금부터 몇 시간 동안 기다릴지 적어 주세요.' : '기본 기한은 ' + defaultResponseHours + '시간이에요.' }}
      공고 마감 전까지만 답할 수 있어요.
    </HelpTip>
    <input :id="id" v-model.number="hours" type="number" min="1" max="8760" step="1" required :disabled="disabled">
  </div>
</template>

<style scoped>
.response-hours { display:grid; gap:4px; min-width:0; }
</style>

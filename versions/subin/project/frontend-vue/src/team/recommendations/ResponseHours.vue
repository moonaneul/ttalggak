<script setup lang="ts">
import { computed, useId } from 'vue'

const hours = defineModel<number | ''>({ required: true })
const props = defineProps<{ disabled: boolean; deadline?: string | null }>()
const hint = useId()
const invalid = computed(() => typeof hours.value !== 'number' || !Number.isInteger(hours.value)
  || hours.value < 1 || hours.value > 8760)
const capped = computed(() => !!props.deadline && !invalid.value
  && Date.parse(props.deadline) < Date.now() + Number(hours.value) * 3600000)
</script>

<template>
  <label>응답 기한(시간)
    <input v-model.number="hours" type="number" required min="1" max="8760" step="1"
      :disabled="disabled" :aria-invalid="invalid" :aria-describedby="hint">
  </label>
  <small :id="hint">
    <span v-if="invalid" role="alert">1부터 8,760까지 정수로 입력해 주세요.</span>
    <template v-else-if="capped">모집 마감이 더 빨라 공고가 마감되면 요청도 만료돼요.</template>
    <template v-else>발송 후 {{ hours }}시간 동안 응답할 수 있어요. 모집이 먼저 끝나면 요청도 마감돼요.</template>
    <template v-if="deadline"> 모집 마감은 {{ new Date(deadline).toLocaleString('ko-KR', { timeZone: 'Asia/Seoul' }) }}(한국 시간)이에요.</template>
  </small>
</template>

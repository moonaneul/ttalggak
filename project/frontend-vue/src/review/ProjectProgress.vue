<script setup lang="ts">
import { computed } from 'vue'
import { Check, ChevronRight } from 'lucide-vue-next'
import { amountFor, journey, latestContract, latestDelivery, pendingRepair } from './journey'

const steps = ['의뢰', '개발자 선택', '계약', '개발', '검수', '지급', '완료']
const active = computed(() => {
  if (journey.complete) return 6
  if (journey.accepted) return 5
  if (latestDelivery()) return 4
  if (latestContract()) return 3
  if (journey.candidate) return 2
  return journey.posting ? 1 : 0
})
const hint = computed(() => {
  if (journey.complete) return '계약한 결과의 검수와 전액 수령 확인을 마쳤어요. 프로젝트 기록을 다시 볼 수 있어요.'
  if (journey.accepted) {
    if (amountFor('pending')) return journey.role === 'developer' ? '지급 기록이 등록됐어요. 받은 금액과 일치하는지 확인해 주세요.' : '지급 기록을 남겼어요. 개발자가 수령을 확인하면 합계에 반영돼요.'
    if (amountFor('confirmed') === latestContract()?.amount) return '계약금 전액 수령이 확인됐어요. 의뢰인이 프로젝트를 완료할 수 있어요.'
    return '검수가 끝났어요. 외부에서 지급한 금액과 개발자의 수령을 기록할 차례예요.'
  }
  if (pendingRepair()) return journey.role === 'developer' ? '수정 요청이 왔어요. 문제를 해결한 뒤 수정본과 확인 증빙을 제출해 주세요.' : '수정 요청이 전달됐어요. 개발자가 수정본을 제출하면 같은 계약으로 다시 확인할 수 있어요.'
  if (latestDelivery()) return latestDelivery()!.version > 1 ? '수정본이 도착했어요. 문제가 해결됐는지 같은 기준으로 다시 확인해 주세요.' : '납품본이 도착했어요. 계약을 기준으로 직접 확인하고 결과를 기록해 주세요.'
  if (latestContract()) {
    if (journey.amendment && latestContract()?.version === 1) return '개발은 계약 v1 기준으로 진행 중이에요. 변경안은 두 사람이 동의한 뒤 적용돼요.'
    return journey.role === 'developer' ? '개발 중에는 진행 내용을 공유하고, 작업을 마치면 결과물과 확인 증빙을 제출해 주세요.' : '개발이 진행 중이에요. 결과물이 제출되면 합의한 기준으로 확인할 수 있어요.'
  }
  if (journey.candidate) return '선택한 개발자와 작업 조건을 정리하고 같은 계약안에 동의해 주세요.'
  if (journey.posting) return '공고를 올렸어요. 후보의 작업 경험과 직접 제출한 제안을 확인해 보세요.'
  return '필요한 기능을 정리하고 공고를 게시해 주세요.'
})
</script>

<template>
  <section class="project-progress" aria-label="외주 진행 단계">
    <ol>
      <li v-for="(step, index) in steps" :key="step" :class="{ past: index < active, current: index === active }" :aria-current="index === active ? 'step' : undefined">
        <Check v-if="index < active" :size="14" aria-hidden="true" /><span>{{ step }}</span><ChevronRight v-if="index < steps.length - 1" class="progress-chevron" :size="13" aria-hidden="true" />
      </li>
    </ol>
    <p>{{ hint }}</p>
  </section>
</template>

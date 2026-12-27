<script setup lang="ts">
import type { RequestItem } from './intake-api'
import { commercialTerm, requirementLabel } from './consultation-items'

withDefaults(defineProps<{ items: RequestItem[]; open?: boolean; label?: string }>(), { label: '초대에 포함된 요구사항' })
const stateLabels: Record<RequestItem['state'], string> = {
  KNOWN: '정해짐',
  UNDECIDED: '미정',
  EXCLUDED: '제외',
}
</script>

<template>
  <details v-if="items.length" :open="open" class="invitation-requirements">
    <summary>{{ label }}</summary>
    <ul>
      <li v-for="item in items" :key="item.itemId ?? item.title">
        <small><template v-if="item.title !== requirementLabel(item.itemKey, item.kind)">{{ requirementLabel(item.itemKey, item.kind) }} · </template>{{ item.state === 'KNOWN' && commercialTerm(item.itemKey) ? '희망 조건' : stateLabels[item.state] }}</small>
        <strong>{{ item.title }}</strong>
        <p v-if="item.text !== item.title">{{ item.text }}</p>
      </li>
    </ul>
  </details>
</template>

<style scoped>
summary { cursor: pointer; font-weight: 600; }
li + li { margin-block-start: .75rem; }
small { display:block; color:var(--blue-dark); }
li p { margin-block: .25rem 0; white-space: pre-wrap; overflow-wrap: anywhere; }
</style>

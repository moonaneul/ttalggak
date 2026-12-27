<script setup lang="ts">
import { displayText } from "./display-label"
import type { RequestItem } from './intake-api'

withDefaults(defineProps<{ items: RequestItem[]; label?: string; open?: boolean }>(), { label: '초대에 포함된 요구사항', open: true })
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
        <strong>{{ displayText(item.title) }}</strong> <small>{{ stateLabels[item.state] }}</small>
        <p>{{ item.text }}</p>
      </li>
    </ul>
  </details>
</template>

<style scoped>
summary { margin:4px 0 10px; font-size:14px; }
ul { list-style:none; padding:0; margin:0; }
li { border-left:3px solid var(--line); padding:4px 12px; }
small { color:var(--muted); margin-left:10px; }
li + li { margin-block-start: .75rem; }
li p { margin-block: .25rem 0; white-space: pre-wrap; overflow-wrap: anywhere; }
.invitation-requirements { margin-block:14px; }
.invitation-requirements summary { font-size:18px; line-height:1.5; margin-bottom:16px; }
.invitation-requirements li { padding:2px 14px; line-height:1.65; border-color:var(--border); }
.invitation-requirements li + li { margin-top:20px; }
.invitation-requirements strong { font-size:16px; }
.invitation-requirements small { font-size:13px; }
.invitation-requirements li p { font-size:15px; margin:6px 0 0; color:var(--muted); }
</style>

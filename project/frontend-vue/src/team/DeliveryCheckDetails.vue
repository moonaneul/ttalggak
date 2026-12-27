<script setup lang="ts">
import { displayText } from "./display-label"
import { computed } from 'vue'
import type { Delivery, DeliveryCheckVerification } from './change-api'

const props = defineProps<{ verification: DeliveryCheckVerification; artifacts: Delivery['artifacts'] }>()
const evidence = computed(() => props.artifacts.filter(item => props.verification.evidenceArtifactIds.includes(item.artifactId)))
</script>

<template>
  <dl class="check-details">
    <div><dt>시험 환경</dt><dd>{{ displayText(verification.testEnvironment) }}</dd></div>
    <div><dt>시험 입력</dt><dd>{{ displayText(verification.testInput) }}</dd></div>
    <div v-if="evidence.length">
      <dt>연결 증빙</dt>
      <dd><ul>
        <li v-for="artifact in evidence" :key="artifact.artifactId">
          <a v-if="/^https?:\/\//i.test(artifact.url)" :href="artifact.url" target="_blank" rel="noopener noreferrer">{{ displayText(artifact.label) }}</a>
          <span v-else>{{ displayText(artifact.label) }}</span>
        </li>
      </ul></dd>
    </div>
  </dl>
</template>

<style scoped>
.check-details { display: grid; gap: .35rem; margin: .5rem 0; }
.check-details div { display: grid; grid-template-columns: 5.5rem minmax(0, 1fr); gap: .5rem; }
.check-details dt { font-weight: 600; }
.check-details dd { margin: 0; white-space: pre-wrap; overflow-wrap: anywhere; }
.check-details ul { margin: 0; padding-left: 1.1rem; }
</style>

<script setup lang="ts">
import { ArrowLeft } from 'lucide-vue-next'
import { developerName, journey } from './journey'
import ProjectProgress from './ProjectProgress.vue'

withDefaults(defineProps<{ title: string; summary: string; section: string; actor?: boolean }>(), { actor: true })
</script>

<template>
  <nav class="crumb" aria-label="페이지 경로"><RouterLink to="/"><ArrowLeft :size="16" /> 홈</RouterLink><span>/</span><span>{{ section }}</span></nav>
  <header class="route-heading flow-heading">
    <div><h1>{{ title }}</h1><p>{{ summary }}</p></div>
    <span v-if="actor !== false" class="status actor-label">{{ journey.role === 'developer' ? developerName() + ' · 개발자' : '레스토랑 사장님 · 의뢰인' }}</span>
  </header>
  <ProjectProgress v-if="actor !== false" />
</template>

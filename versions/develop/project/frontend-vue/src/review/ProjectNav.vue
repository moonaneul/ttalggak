<script setup lang="ts">
import { useRoute } from 'vue-router'
import { journey } from './journey'

const route = useRoute()
const sections = [
  { label: '현재 계약', link: '/project', pages: ['/project'], unlocked: 7 },
  { label: '변경 요청', link: '/analysis', pages: ['/analysis', '/amend'], unlocked: 8 },
  { label: '납품·검수', link: '/delivery', pages: ['/delivery', '/inspection'], unlocked: 10 },
  { label: '지급·완료', link: '/payment', pages: ['/payment'], unlocked: 12 },
]
</script>

<template>
  <nav class="project-nav" aria-label="프로젝트 업무">
    <template v-for="section in sections" :key="section.link">
      <RouterLink v-if="journey.unlocked >= section.unlocked" :to="section.link" :class="{ 'is-active': section.pages.includes(route.path) }">{{ section.label }}</RouterLink>
      <span v-else>{{ section.label }}</span>
    </template>
  </nav>
</template>

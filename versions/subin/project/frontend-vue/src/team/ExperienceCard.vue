<script setup lang="ts">
import { computed } from 'vue'
import { ArrowUpRight } from 'lucide-vue-next'
import GalleryCard from './GalleryCard.vue'
import type { Experience } from './change-api'

const props = defineProps<{ experience: Experience }>()
const period = computed(() => {
  const { startMonth, endMonth, ongoing } = props.experience
  if (ongoing) return startMonth ? startMonth + '부터' : ''
  if (startMonth && endMonth) return startMonth + ' ~ ' + endMonth
  return startMonth ? startMonth + ' 시작' : endMonth ? endMonth + ' 종료' : ''
})
const portfolio = computed(() => {
  const value = props.experience.portfolioUrl
  if (!value) return
  try {
    const url = new URL(value)
    if (['http:', 'https:'].includes(url.protocol) && !url.username && !url.password) return url.href
  } catch {
    // Older entries may contain an invalid URL.
  }
})
</script>

<template>
  <GalleryCard :title="experience.title" kind="project" :badge="experience.ongoing ? '진행 중' : undefined">
    <p class="gallery-meta">
      <strong>{{ experience.roleName }}</strong>
      <span v-if="period">{{ period }}</span>
    </p>
    <p class="gallery-description">{{ experience.summary }}</p>
    <template v-if="portfolio || $slots.actions" #actions>
      <a v-if="portfolio" class="button-link" :href="portfolio" target="_blank" rel="noopener noreferrer">
        포트폴리오 <ArrowUpRight :size="16" aria-hidden="true" />
      </a>
      <slot name="actions" />
    </template>
  </GalleryCard>
</template>

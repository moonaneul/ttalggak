<script setup lang="ts">
import { FileText, FolderOpen, UserRound } from 'lucide-vue-next'

withDefaults(defineProps<{
  title: string
  kind: 'posting' | 'developer' | 'project'
  badge?: string
  badgeState?: string
  heading?: 'h2' | 'h3'
}>(), { heading: 'h3' })

const icons = { posting: FileText, developer: UserRound, project: FolderOpen }
</script>

<template>
  <article class="gallery-card" :class="'gallery-card--' + kind">
    <div class="gallery-card-cover">
      <span class="gallery-card-icon"><component :is="icons[kind]" :size="20" aria-hidden="true" /></span>
      <span v-if="badge" class="badge" :class="{ 'gallery-card-badge': !badgeState }" :data-state="badgeState">{{ badge }}</span>
    </div>
    <div class="gallery-card-content">
      <component :is="heading" class="gallery-card-title">{{ title }}</component>
      <slot />
      <div v-if="$slots.actions" class="gallery-card-actions"><slot name="actions" /></div>
    </div>
  </article>
</template>

<script setup lang="ts">
import { displayText } from "./display-label"
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import { ChevronDown } from 'lucide-vue-next'
import { menuGroups, teamMenu, type TeamMenuItem } from './navigation'

const route = useRoute()
const entries = Object.entries(teamMenu) as [TeamMenuItem, (typeof teamMenu)[TeamMenuItem]][]
const commonLinks = entries.filter(([, item]) => item.group === 'common')
const workGroups = menuGroups.filter(group => group.id !== 'common').map(group => ({
  ...group,
  links: entries.filter(([, item]) => item.group === group.id),
}))
const activeGroup = computed(() => route.meta.menu ? teamMenu[route.meta.menu].group : undefined)
</script>

<template>
  <nav class="app-nav" aria-label="주요 메뉴">
    <div class="nav-group">
      <RouterLink v-for="[name, item] in commonLinks" :key="name" :to="{ name }"
        :class="{ current: route.meta.menu === name }">{{ displayText(item.title) }}</RouterLink>
    </div>
    <details v-for="group in workGroups" :key="group.id" class="work-menu" :open="activeGroup === group.id">
      <summary>{{ displayText(group.title) }}<ChevronDown :size="16" aria-hidden="true" /></summary>
      <div class="nav-group">
        <RouterLink v-for="[name, item] in group.links" :key="name" :to="{ name }"
          :class="{ current: route.meta.menu === name }">{{ displayText(item.title) }}</RouterLink>
      </div>
    </details>
  </nav>
</template>

<style scoped>
.work-menu { border-top: 1px solid var(--border); padding-top: 8px; }
.work-menu > summary {
  display: flex; align-items: center; justify-content: space-between; gap: 8px;
  list-style: none; min-height: 42px; padding: 8px 15px; border-radius: 8px;
  font-weight: 700; color: var(--ink);
}
.work-menu > summary::-webkit-details-marker { display: none; }
.work-menu[open] > summary svg { rotate: 180deg; }
.work-menu .nav-group { padding-inline-start: 8px; }
@media (max-width: 820px) {
  .work-menu { width: 100%; padding-top: 2px; }
  .work-menu .nav-group { padding: 0; }
}
</style>

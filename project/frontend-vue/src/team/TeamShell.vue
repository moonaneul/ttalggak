<script setup lang="ts">
import { useRoute } from 'vue-router'

const route = useRoute()
</script>

<template>
  <header class="team-header">
    <div class="team-nav">
      <a class="brand" href="/demo/#/" aria-label="딸깍 홈">딸깍</a>
      <nav aria-label="계정 메뉴">
        <RouterLink v-if="!route.meta.requiresMember" :to="{ name: 'login' }">로그인</RouterLink>
        <RouterLink v-if="route.meta.requiresMember" :to="{ name: 'intake' }">의뢰와 초대</RouterLink>
        <RouterLink v-if="route.meta.requiresMember" :to="{ name: 'recruitment' }">공개 모집</RouterLink>
        <RouterLink :to="{ name: 'mypage' }">마이페이지</RouterLink>
      </nav>
    </div>
  </header>
  <RouterView :key="route.path" />
</template>

<style scoped>
.team-header { background: var(--paper); border-bottom: 1px solid var(--border); }
.team-nav { width: min(1100px, calc(100% - 2rem)); margin: 0 auto; min-height: 60px; display: flex;
  justify-content: space-between; align-items: center; gap: .75rem; }
.brand { font-size: 1.25rem; font-weight: 850; }
nav { display: flex; align-items: center; gap: 1rem; font-weight: 650; }
.router-link-exact-active { color: var(--blue-dark); }
</style>

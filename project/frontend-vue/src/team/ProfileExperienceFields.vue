<script setup lang="ts">
const experience = defineModel<{
  title: string; roleName: string; summary: string; startMonth: string; endMonth: string
  ongoing: boolean; portfolioUrl: string
}>({ required: true })
</script>

<template>
  <label>프로젝트명 <input v-model="experience.title" required maxlength="160"></label>
  <label>담당 역할 <input v-model="experience.roleName" required maxlength="120"></label>
  <label>구현 내용 <textarea v-model="experience.summary" required maxlength="4000" rows="4"></textarea></label>
  <label>시작 월 <input v-model="experience.startMonth" type="month"></label>
  <label v-if="!experience.ongoing">종료 월 <input v-model="experience.endMonth" type="month"></label>
  <label class="account-check"><input v-model="experience.ongoing" type="checkbox"> 진행 중</label>
  <label>포트폴리오 링크 <input v-model="experience.portfolioUrl" type="url" maxlength="1000" placeholder="https://"></label>
</template>

<style scoped>
textarea { resize: vertical; min-height: 6rem; padding: .65rem; font: inherit;
  border: 1px solid var(--border); border-radius: .5rem; }
</style>

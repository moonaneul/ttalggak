<script setup lang="ts">
import { UsersRound } from 'lucide-vue-next'
import { people, type PersonId } from '../studio-content'
import { journey, selectRole } from './journey'

defineProps<{ candidates?: PersonId[] }>()
</script>

<template>
  <div class="demo-only role-picker" role="group" aria-label="시연 역할 전환">
    <span><UsersRound :size="17" /> 시연 참여자</span>
    <button class="inline-option" type="button" :aria-pressed="journey.role === 'owner'" @click="selectRole('owner')">의뢰인으로 보기</button>
    <button v-for="id in candidates ?? (journey.candidate ? [journey.candidate] : [])" :key="id" class="inline-option" type="button" :aria-pressed="journey.role === 'developer' && journey.account === id" @click="selectRole('developer', id)">{{ people[id].name }}로 보기</button>
  </div>
</template>

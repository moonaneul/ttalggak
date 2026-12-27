<script setup lang="ts">
import { computed } from 'vue'
import type { socialStatus } from './change-api'
import { beginSocialLogin } from './session-api-client'

const props = defineProps<{
  status: Awaited<ReturnType<typeof socialStatus>>
  intent: 'login' | 'signup'
}>()
const providers = [
  { id: 'kakao', name: '카카오', enabled: 'kakaoEnabled' },
  { id: 'naver', name: '네이버', enabled: 'naverEnabled' },
] as const
const signup = computed(() => props.intent === 'signup')
</script>

<template>
  <div class="provider-buttons">
    <template v-for="provider in providers" :key="provider.id">
    <a v-if="status[provider.enabled] && (!signup || status.testSignupEnabled)" class="provider" :class="provider.id"
      @click="beginSocialLogin"
      :href="'/api/v1/social/authorization/' + provider.id + (signup ? '?intent=signup' : '')">
      {{ provider.name }}로 {{ signup ? '회원가입' : '로그인' }}
    </a>
    <button v-else type="button" class="provider" :class="provider.id" disabled>{{ provider.name }}로 {{ signup ? '회원가입' : '로그인' }}</button>
    </template>
  </div>
</template>

<style scoped>
.provider-buttons { display: grid; gap: .625rem; }
.provider { display: block; border-radius: .65rem; padding: .75rem 1rem; text-align: center; text-decoration: none; font-weight: 700; }
.kakao { background: #fee500; color: #161716; }
.naver { background: #09783e; color: white; }
</style>

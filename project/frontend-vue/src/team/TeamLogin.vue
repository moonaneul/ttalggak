<script setup lang="ts">
import SocialProviderLinks from './SocialProviderLinks.vue'
import { computed, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import { socialStatus } from './change-api'
import { beginSocialLogin } from './session-api-client'
const props = withDefaults(defineProps<{ mode?: 'login' | 'signup' }>(), { mode: 'login' })
const route = useRoute()
const socialProviders = [
  { id: 'kakao', name: '카카오', statusKey: 'kakaoEnabled' },
  { id: 'naver', name: '네이버', statusKey: 'naverEnabled' },
] as const
const providers = ref<Awaited<ReturnType<typeof socialStatus>> | null>(null)
const signup = computed(() => props.mode === 'signup')
const ready = ref(false)
const failed = ref(false)
const action = computed(() => signup.value ? '회원가입' : '로그인')
const unavailable = computed(() => socialProviders.filter(provider => !providers.value?.[provider.statusKey]))
const callbackError = computed(() => ({
  denied: '인증을 취소했거나 소셜 계정에서 로그인을 허용하지 않았어요.',
  session: '로그인을 시작한 탭에서 다시 시도해 주세요.',
  configuration: '소셜 로그인 설정에 문제가 있어요. 관리자에게 문의해 주세요.',
  token: '인증을 마치지 못했어요. 다시 로그인해 주세요.',
  rejected_code: '인증 코드가 유효하지 않아요. 다시 로그인해 주세요.',
  token_request: '소셜 계정에서 로그인 요청을 거절했어요. 문제가 계속되면 관리자에게 문의해 주세요.',
  provider_unavailable: '소셜 로그인 서비스가 응답하지 않아요. 잠시 후 다시 시도해 주세요.',
  profile: '가입에 필요한 계정 정보를 받지 못했어요.',
  network: '소셜 로그인 서비스에 연결할 수 없어요.',
  account: '현재 이 딸깍 계정으로 로그인할 수 없어요.',
  failed: '소셜 로그인을 완료하지 못했어요. 다시 시도해 주세요.',
  expired: '가입 요청이 만료됐어요. 회원가입을 다시 시작해 주세요.',
  already_registered: '이미 가입한 계정이에요. 같은 소셜 계정으로 로그인해 주세요.',
} as Record<string, string>)[String(route.query.social ?? '')])

async function loadProviders() {
  ready.value = failed.value = false
  providers.value = null
  try { providers.value = await socialStatus() }
  catch { failed.value = true }
  finally { ready.value = true }
}
onMounted(loadProviders)
</script>
<template>
  <p v-if="callbackError" role="alert" class="error">{{ callbackError }}</p>
  <div v-if="route.query.social === 'not_registered' && ready" class="message" role="status">
    <p>아직 연결된 계정이 없어요. 기존 아이디가 있다면 로그인 후 회원정보에서 연결해 주세요.</p>
    <RouterLink v-if="providers?.testSignupEnabled && providers.pendingProvider" to="/signup" class="button-link" @click="beginSocialLogin">
      {{ providers.pendingProvider === 'kakao' ? '카카오' : '네이버' }}로 회원가입 이어가기
    </RouterLink>
  </div>
  <section class="provider-list" :aria-label="'소셜 ' + action">
    <RouterLink v-if="signup && providers?.testSignupEnabled && providers.pendingProvider" to="/signup" class="button-link" @click="beginSocialLogin">
      소셜 가입 이어가기
    </RouterLink>
    <SocialProviderLinks v-if="providers" :status="providers" :intent="mode" />
    <template v-else>
      <button v-for="provider in socialProviders" :key="provider.id" type="button" :class="['provider', provider.id]" disabled>{{ provider.name }}로 {{ action }}</button>
    </template>
    <p v-if="!ready" class="muted" role="status">소셜 {{ action }} 상태를 확인하는 중…</p>
    <div v-else-if="failed" class="message">
      <p role="status">소셜 {{ action }} 상태를 확인하지 못했어요.</p>
      <button type="button" @click="loadProviders">다시 확인</button>
    </div>
    <p v-else-if="signup && !providers?.testSignupEnabled" class="muted" role="status">
      이 환경에서는 소셜 회원가입을 이용할 수 없어요. 아래에서 아이디로 가입해 주세요.
    </p>
    <p v-else-if="unavailable.length" class="muted" role="status">
      {{ unavailable.map(provider => provider.name).join('·') }} {{ action }}은 지금 이용할 수 없어요.
    </p>
  </section>
</template>
<style scoped>
.provider-list {display:grid;gap:.625rem;margin-top:1rem}
.provider-list .provider {display:block;width:100%;text-decoration:none;padding:.75rem 1rem;border-radius:.65rem;text-align:center;font-weight:700}
.provider-list .kakao {background:#fee500;color:#161716}
.provider-list .naver {background:#09783e;color:white}
</style>

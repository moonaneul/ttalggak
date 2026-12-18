<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { nextQuery, rememberEntry } from './navigation'
import { socialStatus } from './change-api'
import { beginSocialLogin } from './session-api-client'
const props = withDefaults(defineProps<{ mode?: 'login' | 'signup' }>(), { mode: 'login' })
const route = useRoute()
const router = useRouter()
function startProvider() {
  rememberEntry(router, route.query.next)
  beginSocialLogin()
}
const socialProviders = [
  { id: 'kakao', name: '카카오', statusKey: 'kakaoEnabled' },
  { id: 'naver', name: '네이버', statusKey: 'naverEnabled' },
] as const
const providers = ref<Awaited<ReturnType<typeof socialStatus>> | null>(null)
const signup = computed(() => props.mode === 'signup')
const ready = ref(false)
const failed = ref(false)
const links = computed(() => !signup.value ? socialProviders
  : providers.value?.testSignupEnabled ? socialProviders.filter(provider => providers.value?.[provider.statusKey]) : [])
const callbackError = computed(() => ({
  denied: '소셜 로그인이 취소되었거나 승인을 받지 못했어요. 다시 시도하거나 아이디로 로그인해 주세요.',
  session: '같은 브라우저 탭에서 소셜 로그인을 다시 시작해 주세요.',
  configuration: '지금은 소셜 로그인을 사용할 수 없어요. 아이디로 로그인하거나 잠시 후 다시 시도해 주세요.',
  token: '로그인을 완료하지 못했어요. 소셜 로그인을 다시 시작해 주세요.',
  rejected_code: '인증 코드가 거절됐어요. 로그인 버튼을 눌러 다시 시도해 주세요.',
  token_request: '소셜 계정 확인이 지연되고 있어요. 잠시 후 로그인 버튼을 다시 눌러 주세요.',
  provider_unavailable: '소셜 로그인 제공자가 일시적으로 응답하지 않아요. 잠시 후 다시 시도해 주세요.',
  profile: '소셜 계정을 확인하지 못했어요. 해당 계정으로 다시 인증해 주세요.',
  network: '소셜 로그인 서비스에 연결할 수 없어요. 잠시 후 다시 시도해 주세요.',
  account: '현재 이 딸깍 계정으로 로그인할 수 없어요.',
  failed: '소셜 로그인을 완료하지 못했어요. 다시 시도해 주세요.',
  expired: '가입 요청이 만료됐어요. 회원가입을 다시 시작해 주세요.',
  already_registered: '이미 가입된 소셜 계정이에요. 해당 제공자의 로그인 버튼을 눌러 주세요.',
} as Record<string, string>)[String(route.query.social ?? '')])

async function loadProviders() {
  ready.value = failed.value = false
  try { providers.value = await socialStatus() }
  catch { failed.value = true }
  finally { ready.value = true }
}
onMounted(loadProviders)
</script>
<template>
  <p v-if="callbackError" role="alert" class="error">{{ callbackError }}</p>
  <p v-if="route.query.social === 'not_registered'" class="message" role="status">
    연결된 계정이 없어요. 기존 아이디로 로그인한 후 회원정보에서 연결해 주세요.
  </p>
  <section v-if="links.length" class="provider-list" :aria-label="signup ? '소셜 회원가입' : '소셜 로그인'">
    <RouterLink v-if="providers?.pendingProvider && providers.testSignupEnabled" :to="{ name: 'signup', query: nextQuery(router, route.query.next) }" class="button-link" @click="beginSocialLogin">
      소셜 가입 이어가기
    </RouterLink>
    <template v-for="provider in links" :key="provider.id">
      <a v-if="ready && providers?.[provider.statusKey]" :class="['provider', provider.id]" @click="startProvider"
        :href="'/api/v1/social/authorization/' + provider.id + (signup ? '?intent=signup' : '')">
        {{ provider.name }}로 {{ signup ? '테스트 회원가입' : '로그인' }}
      </a>
      <button v-else type="button" :class="['provider', provider.id]" disabled>{{ provider.name }}로 로그인</button>
    </template>
    <small v-if="!signup && ready && (providers?.kakaoEnabled || providers?.naverEnabled)">기존에 가입했거나 회원정보에서 연결한 계정으로 로그인하세요.</small>
    <p v-if="!signup && !ready" class="muted" role="status">소셜 로그인 상태를 확인하는 중…</p>
    <div v-else-if="!signup && failed" class="message">
      <p role="status">소셜 로그인 상태를 확인하지 못했어요.</p>
      <button type="button" @click="loadProviders">다시 확인</button>
    </div>
    <p v-else-if="!signup && links.some(provider => !providers?.[provider.statusKey])" class="muted" role="status">
      {{ links.filter(provider => !providers?.[provider.statusKey]).map(provider => provider.name).join('·') }} 로그인은 현재 사용할 수 없어요. 아이디와 비밀번호로 로그인해 주세요.
    </p>
  </section>
</template>
<style scoped>
.provider-list {display:grid;gap:.625rem;margin-top:1rem}
.provider-list .provider {display:block;width:100%;text-decoration:none;padding:.75rem 1rem;border-radius:.65rem;text-align:center;font-weight:700}
.provider-list .kakao {background:#fee500;color:#161716}
.provider-list .naver {background:#09783e;color:white}
.provider-list button.provider:disabled { background:#f1f4f8; color:#566379; border:1px solid var(--line); }
.provider-list a.provider { min-height: 46px; }
</style>

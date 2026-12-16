<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { nextQuery, rememberEntry } from './navigation'
import { socialStatus } from './change-api'
import { beginSocialLogin } from './session-api-client'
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
const callbackError = computed(() => ({
  denied: '소셜 인증이 취소되거나 제공자가 접근을 거절했어요.',
  session: '같은 브라우저 탭에서 소셜 로그인을 다시 시작해 주세요.',
  configuration: '지금은 소셜 로그인을 사용할 수 없어요. 아이디로 로그인하거나 잠시 후 다시 시도해 주세요.',
  token: '로그인을 완료하지 못했어요. 소셜 로그인을 다시 시작해 주세요.',
  rejected_code: '인증 코드가 거절됐어요. 로그인 버튼을 눌러 다시 시도해 주세요.',
  token_request: '소셜 계정 확인이 지연되고 있어요. 잠시 후 로그인 버튼을 다시 눌러 주세요.',
  provider_unavailable: '소셜 로그인 제공자가 일시적으로 응답하지 않아요. 잠시 후 다시 시도해 주세요.',
  profile: '가입에 필요한 이용자 식별자를 받지 못했어요.',
  network: '딸깍 서버에서 인증 제공자에 연결할 수 없어요.',
  account: '현재 이 딸깍 계정으로 로그인할 수 없어요.',
  failed: '소셜 로그인을 완료하지 못했어요. 다시 시도해 주세요.',
  expired: '가입 요청이 만료됐어요. 회원가입을 다시 시작해 주세요.',
  already_registered: '이미 가입된 소셜 계정이에요. 해당 제공자의 로그인 버튼을 눌러 주세요.',
} as Record<string, string>)[String(route.query.social ?? '')])

onMounted(async () => { providers.value = await socialStatus().catch(() => null) })
</script>
<template>
  <p v-if="callbackError" role="alert" class="error">{{ callbackError }}</p>
  <p v-if="route.query.social === 'not_registered'" class="message" role="status">
    연결된 계정이 없어요. 기존 아이디로 로그인한 후 회원정보에서 연결해 주세요.
  </p>
  <section v-if="providers?.kakaoEnabled || providers?.naverEnabled" class="provider-list" aria-label="소셜 로그인">
    <template v-for="p in socialProviders" :key="p.id">
      <a v-if="providers[p.statusKey]" :class="['provider',p.id]" @click="startProvider"
        :href="'/api/v1/social/authorization/' + p.id">{{ p.name }}로 로그인</a>
    </template>
    <small>기존에 가입했거나 회원정보에서 연결한 계정으로 로그인하세요.</small>
    <template v-if="providers.testSignupEnabled">
      <RouterLink v-if="providers.pendingProvider" :to="{ name: 'signup', query: nextQuery(router, route.query.next) }" @click="beginSocialLogin">테스트 가입 이어가기</RouterLink>
      <template v-for="p in socialProviders" :key="p.id">
        <a v-if="providers[p.statusKey]" class="text-link" @click="startProvider"
          :href="'/api/v1/social/authorization/' + p.id + '?intent=signup'">{{ p.name }} 테스트 회원가입</a>
      </template>
    </template>
  </section>
</template>
<style scoped>
.provider-list {display:grid;gap:.625rem;margin-top:1rem}
.provider-list .provider {display:block;text-decoration:none;padding:.75rem 1rem;border-radius:.65rem;text-align:center;font-weight:700}
.provider-list .kakao {background:#fee500;color:#161716}
.provider-list .naver {background:#09783e;color:white}
</style>

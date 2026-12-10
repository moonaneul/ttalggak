<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ApiError, currentMember, login, socialStatus } from './change-api'

const route = useRoute()
const router = useRouter()
const loginId = ref('')
const password = ref('')
const providers = ref<Awaited<ReturnType<typeof socialStatus>> | null>(null)
const busy = ref(false)
const loading = ref(true)
const error = ref('')
const destination = computed(() => route.query.next === 'projects' ? 'projects' : 'mypage')
const callbackError = computed(() => ({
  denied: '소셜 인증이 취소되거나 제공자가 접근을 거절했어요.',
  session: '같은 브라우저 탭에서 소셜 로그인을 다시 시작해 주세요.',
  configuration: '앱 인증에 실패했어요. 서버에 입력한 키와 시크릿이 같은 앱의 값인지 확인해 주세요.',
  token: '로그인 토큰을 받지 못했어요. 처음부터 다시 로그인해 주세요.',
  rejected_code: '인증 코드가 거절됐어요. 로그인 버튼을 눌러 다시 시도해 주세요.',
  token_request: '제공자가 토큰 발급 요청을 거절했어요. 앱의 콜백 주소와 서버 설정을 확인해 주세요.',
  provider_unavailable: '소셜 로그인 제공자가 일시적으로 응답하지 않아요. 잠시 후 다시 시도해 주세요.',
  profile: '가입에 필요한 이용자 식별자를 받지 못했어요.',
  network: '딸깍 서버에서 인증 제공자에 연결할 수 없어요.',
  account: '현재 이 딸깍 계정으로 로그인할 수 없어요.',
  failed: '소셜 로그인을 완료하지 못했어요. 다시 시도해 주세요.',
  expired: '가입 요청이 만료됐어요. 소셜 로그인을 다시 시작해 주세요.',
} as Record<string, string>)[String(route.query.social ?? '')])

onMounted(async () => {
  try {
    await currentMember()
    await router.replace({ name: destination.value })
  } catch (cause) {
    if (!(cause instanceof ApiError && cause.status === 401)) {
      error.value = '서버 연결을 확인해 주세요.'
    }
    providers.value = await socialStatus().catch(() => null)
  } finally {
    loading.value = false
  }
})

async function signIn() {
  if (busy.value) return
  busy.value = true
  error.value = ''
  try {
    await login(loginId.value.trim(), password.value)
    await router.replace({ name: destination.value })
  } catch (cause) {
    error.value = cause instanceof ApiError && cause.code === 'INVALID_CREDENTIALS'
      ? '아이디와 비밀번호를 확인해 주세요.'
      : '로그인을 완료하지 못했어요. 다시 시도해 주세요.'
  } finally {
    password.value = ''
    busy.value = false
  }
}
</script>

<template>
  <main class="account-page">
    <h1>로그인</h1>
    <p v-if="error || callbackError" role="alert" class="account-error">{{ error || callbackError }}</p>
    <p v-if="loading" role="status">로그인 상태를 확인하고 있어요.</p>
    <template v-else>
      <form class="account-panel" @submit.prevent="signIn">
        <label>아이디<input v-model="loginId" required autocomplete="username"></label>
        <label>비밀번호<input v-model="password" type="password" required autocomplete="current-password"></label>
        <button class="button primary" :disabled="busy" type="submit">로그인</button>
      </form>
      <div v-if="providers?.kakaoEnabled || providers?.naverEnabled" class="account-panel">
        <a v-if="providers.naverEnabled" class="provider naver" href="/api/v1/social/authorization/naver">네이버로 로그인</a>
        <a v-if="providers.kakaoEnabled" class="provider kakao" href="/api/v1/social/authorization/kakao">카카오로 로그인</a>
        <RouterLink v-if="providers.pendingProvider" :to="{ name: 'signup' }">가입 계속하기</RouterLink>
        <p v-else class="provider-note">처음 이용하는 소셜 계정은 인증 후 회원가입 화면으로 이동해요.</p>
      </div>
    </template>
  </main>
</template>

<style scoped>
.provider { padding: .625rem 1rem; border-radius: .55rem; text-align: center; font-weight: 700; }
.provider-note { margin: 0; color: var(--muted); font-size: .875rem; }
.kakao { background: #fee500; color: #161716; }
.naver { background: #09783e; color: white; }
</style>

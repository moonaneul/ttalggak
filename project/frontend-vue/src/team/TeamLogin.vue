<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ApiError, currentMember, login, socialStatus } from './change-api'

const route = useRoute()
const router = useRouter()
const loginId = ref('')
const password = ref('')
const socialProviders = [
  { id: 'kakao', name: '카카오', statusKey: 'kakaoEnabled' },
  { id: 'naver', name: '네이버', statusKey: 'naverEnabled' },
] as const
const providers = ref<Awaited<ReturnType<typeof socialStatus>> | null>(null)
const busy = ref(false)
const loading = ref(true)
const error = ref('')
const notice = computed(() => route.query.registered === '1' ? '회원가입을 완료했어요. 새 아이디로 로그인해 주세요.' : '')
const destination = computed(() => route.query.next === 'projects' || route.query.next === 'profile' || route.query.next === 'intake' ? route.query.next : 'mypage')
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
  expired: '가입 요청이 만료됐어요. 회원가입을 다시 시작해 주세요.',
  already_registered: '이미 가입된 소셜 계정이에요. 해당 제공자의 로그인 버튼을 눌러 주세요.',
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
    <p v-else-if="notice" role="status">{{ notice }}</p>
    <p v-if="loading" role="status">로그인 상태를 확인하고 있어요.</p>
    <template v-else>
      <section v-if="route.query.social === 'not_registered'" class="account-panel" aria-label="처음 이용하는 계정">
        <p role="status">소셜 인증은 끝났지만 이 계정으로 딸깍에 가입한 기록이 없어요. 방금 인증한 서비스로 회원가입을 완료해 주세요.</p>
        <template v-for="provider in socialProviders" :key="provider.id">
          <a v-if="providers?.[provider.statusKey]" :class="['provider', provider.id]"
            :href="'/api/v1/social/authorization/' + provider.id + '?intent=signup'">{{ provider.name }}로 회원가입</a>
        </template>
        <RouterLink :to="{ name: 'login' }">다른 계정으로 로그인</RouterLink>
      </section>
      <template v-else>
      <section class="account-panel" aria-label="로그인 방법">
        <form class="login-form" @submit.prevent="signIn">
          <label>아이디<input v-model="loginId" required autocomplete="username"></label>
          <label>비밀번호<input v-model="password" type="password" required autocomplete="current-password"></label>
          <button class="button primary" :disabled="busy" type="submit">로그인</button>
        </form>
        <template v-for="provider in socialProviders" :key="provider.id">
          <a v-if="providers?.[provider.statusKey]" :class="['provider', provider.id]"
            :href="'/api/v1/social/authorization/' + provider.id">{{ provider.name }}로 로그인</a>
          <button v-else :class="['provider', provider.id]" type="button" disabled>{{ provider.name }}로 로그인</button>
        </template>
      </section>
      <section class="account-panel" aria-labelledby="signup-title">
        <h2 id="signup-title">회원가입</h2>
        <RouterLink class="button provider" :to="{ name: 'local-signup' }">일반 회원가입</RouterLink>
        <template v-for="provider in socialProviders" :key="provider.id">
          <a v-if="providers?.[provider.statusKey]" :class="['provider', provider.id]"
            :href="'/api/v1/social/authorization/' + provider.id + '?intent=signup'">{{ provider.name }}로 회원가입</a>
          <button v-else :class="['provider', provider.id]" type="button" disabled>{{ provider.name }}로 회원가입</button>
        </template>
        <p v-if="!providers?.kakaoEnabled || !providers?.naverEnabled" class="provider-note">
          비활성화된 소셜 버튼은 현재 서버에서 사용할 수 없어요.
        </p>
      </section>
      </template>
    </template>
  </main>
</template>

<style scoped>
.login-form { display: grid; gap: 1rem; }
#signup-title { margin: 0; font-size: 1.25rem; }
.provider { padding: .625rem 1rem; border-radius: .55rem; text-align: center; font-weight: 700; }
.provider:disabled { opacity: .45; cursor: not-allowed; border: 0; }
.provider-note { margin: 0; color: var(--muted); font-size: .875rem; }
.kakao { background: #fee500; color: #161716; }
.naver { background: #09783e; color: white; }
</style>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import {
  ApiError, cancelSocialSignup, registrationPolicy, socialSignup, socialStatus,
} from './change-api'

const emit = defineEmits<{ signedIn: [nickname: string] }>()
const status = ref<Awaited<ReturnType<typeof socialStatus>> | null>(null)
const policy = ref<Awaited<ReturnType<typeof registrationPolicy>> | null>(null)
const nickname = ref('')
const termsAgreed = ref(false)
const privacyAgreed = ref(false)
const busy = ref(false)
const error = ref('')

onMounted(async () => {
  const url = new URL(window.location.href)
  const result = url.searchParams.get('social')
  if (result) {
    url.searchParams.delete('social')
    window.history.replaceState(null, '', url)
  }
  if (result) {
    error.value = ({
      denied: '네이버 또는 카카오에서 인증이 취소되거나 접근을 거절했어요. 앱의 테스트 이용자 설정도 확인해 주세요.',
      session: '로그인 요청을 이어받지 못했어요. 같은 브라우저 탭에서 다시 시작해 주세요.',
      configuration: '앱 인증 설정을 확인해 주세요. Client ID와 Secret이 같은 앱의 값이어야 해요.',
      token: '제공자가 인증 코드를 받아들이지 않았어요. 앱에 등록된 콜백 주소를 확인해 주세요.',
      profile: '제공자에게서 가입에 필요한 이용자 식별자를 받지 못했어요.',
      network: '딸깍 서버에서 인증 제공자에 연결할 수 없어요.',
      account: '현재 이 딸깍 계정으로 로그인할 수 없어요.',
      failed: '소셜 로그인을 완료하지 못했어요. 다시 시도해 주세요.',
    } as Record<string, string>)[result] ?? ''
  }
  try {
    status.value = await socialStatus()
    if (status.value.pendingProvider) policy.value = await registrationPolicy()
    if (result === 'signup' && !status.value.pendingProvider) {
      error.value = '가입 요청이 만료됐어요. 소셜 로그인을 다시 시작해 주세요.'
    }
  } catch {
    if (result) error.value = '소셜 가입을 준비하지 못했어요. 다시 시도해 주세요.'
  }
})

async function submit() {
  const docs = policy.value
  if (!docs || busy.value) return
  busy.value = true
  error.value = ''
  try {
    const account = await socialSignup(nickname.value.trim(), docs.terms.version,
      docs.privacy.version, termsAgreed.value, privacyAgreed.value)
    emit('signedIn', account.nickname)
  } catch (cause) {
    const code = cause instanceof ApiError ? cause.code : ''
    if (code === 'POLICY_VERSION_CHANGED') {
      termsAgreed.value = privacyAgreed.value = false
      policy.value = await registrationPolicy().catch(() => null)
    }
    if (status.value && ['SOCIAL_SIGNUP_EXPIRED', 'SOCIAL_ACCOUNT_EXISTS'].includes(code)) {
      status.value.pendingProvider = null
    }
    error.value = ({
      SOCIAL_SIGNUP_CONFLICT: '이미 사용 중인 닉네임이거나 가입된 계정이에요.',
      SOCIAL_ACCOUNT_EXISTS: '이미 가입된 계정이에요. 소셜 로그인을 다시 시작해 주세요.',
      SOCIAL_SIGNUP_EXPIRED: '가입 요청이 만료됐어요. 소셜 로그인을 다시 시작해 주세요.',
      POLICY_VERSION_CHANGED: '약관이 바뀌었어요. 바뀐 내용을 확인해 주세요.',
      CSRF_INVALID: '가입 요청을 확인하지 못했어요. 화면을 새로고침하고 다시 시도해 주세요.',
      SOCIAL_CONSENT_REQUIRED: '이용약관과 개인정보처리방침에 모두 동의해 주세요.',
      VALIDATION_FAILED: '닉네임은 앞뒤 공백 없이 2~20자로 입력해 주세요.',
      DATABASE_UNAVAILABLE: '가입 정보를 저장하는 중 서버 오류가 발생했어요.',
      ALREADY_AUTHENTICATED: '이미 로그인되어 있어요. 화면을 새로고침해 주세요.',
      INTERNAL_ERROR: '서버에서 가입 요청을 처리하지 못했어요.',
    } as Record<string, string>)[code] ?? '가입 요청 결과를 확인하지 못했어요. 잠시 후 다시 시도해 주세요.'
  } finally {
    busy.value = false
  }
}

async function cancel() {
  busy.value = true
  try {
    await cancelSocialSignup()
    if (status.value) status.value.pendingProvider = null
    policy.value = null
    error.value = ''
  } catch {
    error.value = '가입 취소 요청을 완료하지 못했어요. 다시 시도해 주세요.'
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <section v-if="error || status?.kakaoEnabled || status?.naverEnabled" aria-label="소셜 로그인">
    <p v-if="error" class="failure" role="alert">{{ error }}</p>
    <form v-if="status?.pendingProvider && policy" class="signup" @submit.prevent="submit">
      <h2>{{ status.pendingProvider === 'kakao' ? '카카오' : '네이버' }}로 회원가입</h2>
      <label>딸깍 닉네임
        <input v-model="nickname" required minlength="2" maxlength="20" autocomplete="nickname">
      </label>
      <details><summary>이용약관 보기</summary><p>{{ policy.terms.content }}</p></details>
      <label><input v-model="termsAgreed" required type="checkbox"> 이용약관에 동의합니다.</label>
      <details><summary>개인정보처리방침 보기</summary><p>{{ policy.privacy.content }}</p></details>
      <label><input v-model="privacyAgreed" required type="checkbox"> 개인정보처리방침에 동의합니다.</label>
      <div class="actions">
        <button type="submit" :disabled="busy">가입하기</button>
        <button type="button" :disabled="busy" @click="cancel">취소</button>
      </div>
    </form>
    <div v-else class="actions">
      <a v-if="status?.kakaoEnabled" class="kakao" href="/api/v1/social/authorization/kakao">카카오로 계속하기</a>
      <a v-if="status?.naverEnabled" class="naver" href="/api/v1/social/authorization/naver">네이버로 계속하기</a>
    </div>
  </section>
</template>

<style scoped>
section { margin-block: 1rem; }
.signup { display: grid; gap: .75rem; padding: 1rem; border: 1px solid #d2d8d7; border-radius: .75rem; }
h2 { margin: 0; font-size: 1.2rem; }
details p { white-space: pre-wrap; }
.actions { display: flex; flex-wrap: wrap; gap: .6rem; }
.actions a, .actions button { padding: .65rem .8rem; border-radius: .5rem; font: inherit; }
.actions a { text-decoration: none; color: #161716; }
.kakao { background: #fee500; }
.actions .naver { background: #09783e; color: white; }
.failure { color: #9c2626; }
</style>

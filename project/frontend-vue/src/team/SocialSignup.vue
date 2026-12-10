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
  if (result === 'failed') error.value = '소셜 로그인이 취소되었거나 실패했어요. 다시 시도해 주세요.'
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
    } as Record<string, string>)[code] ?? '가입을 완료하지 못했어요. 입력 내용을 확인해 주세요.'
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

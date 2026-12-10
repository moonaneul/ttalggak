<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import {
  ApiError, cancelSocialSignup, registrationPolicy, socialSignup, socialStatus,
} from './change-api'

const router = useRouter()
const loading = ref(true)
const status = ref<Awaited<ReturnType<typeof socialStatus>> | null>(null)
const policy = ref<Awaited<ReturnType<typeof registrationPolicy>> | null>(null)
const nickname = ref('')
const termsAgreed = ref(false)
const privacyAgreed = ref(false)
const busy = ref(false)
const error = ref('')

async function loadSignup() {
  loading.value = true
  error.value = ''
  try {
    status.value = await socialStatus()
    if (!status.value.pendingProvider) {
      await router.replace({ name: 'login', query: { social: 'expired' } })
      return
    }
    policy.value = await registrationPolicy()
  } catch {
    error.value = '가입 화면을 불러오지 못했어요. 다시 시도해 주세요.'
  } finally {
    loading.value = false
  }
}

onMounted(loadSignup)

async function submit() {
  const docs = policy.value
  if (!docs || busy.value) return
  busy.value = true
  error.value = ''
  try {
    await socialSignup(nickname.value.trim(), docs.terms.version,
      docs.privacy.version, termsAgreed.value, privacyAgreed.value)
    await router.replace({ name: 'mypage' })
  } catch (cause) {
    const code = cause instanceof ApiError ? cause.code : ''
    if (code === 'POLICY_VERSION_CHANGED') {
      termsAgreed.value = privacyAgreed.value = false
      policy.value = await registrationPolicy().catch(() => null)
    }
    if (code === 'ALREADY_AUTHENTICATED') {
      await router.replace({ name: 'mypage' })
      return
    }
    if (['SOCIAL_SIGNUP_EXPIRED', 'SOCIAL_ACCOUNT_EXISTS'].includes(code)) {
      await router.replace({ name: 'login', query: code === 'SOCIAL_SIGNUP_EXPIRED' ? { social: 'expired' } : {} })
      return
    }
    error.value = ({
      SOCIAL_SIGNUP_CONFLICT: '이미 사용 중인 닉네임이거나 가입된 계정이에요.',
      POLICY_VERSION_CHANGED: '약관이 바뀌었어요. 바뀐 내용을 확인해 주세요.',
      CSRF_INVALID: '가입 요청을 확인하지 못했어요. 화면을 새로고침하고 다시 시도해 주세요.',
      SOCIAL_CONSENT_REQUIRED: '이용약관과 개인정보처리방침에 모두 동의해 주세요.',
      VALIDATION_FAILED: '닉네임은 앞뒤 공백 없이 2~20자로 입력해 주세요.',
      DATABASE_UNAVAILABLE: '가입 정보를 저장하는 중 서버 오류가 발생했어요.',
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
    await router.replace({ name: 'login' })
  } catch {
    error.value = '가입 취소 요청을 완료하지 못했어요. 다시 시도해 주세요.'
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <main class="account-page">
    <h1>{{ status?.pendingProvider === 'kakao' ? '카카오로 회원가입' :
      status?.pendingProvider === 'naver' ? '네이버로 회원가입' : '회원가입' }}</h1>
    <p v-if="error" class="account-error" role="alert">{{ error }}</p>
    <p v-if="loading" role="status">가입 화면을 준비하고 있어요.</p>
    <form v-else-if="status?.pendingProvider && policy" class="account-panel" @submit.prevent="submit">
      <label>딸깍 닉네임
        <input v-model="nickname" required minlength="2" maxlength="20" autocomplete="nickname">
      </label>
      <details><summary>이용약관 보기</summary><p>{{ policy.terms.content }}</p></details>
      <label class="account-check"><input v-model="termsAgreed" required type="checkbox"> 이용약관에 동의합니다.</label>
      <details><summary>개인정보처리방침 보기</summary><p>{{ policy.privacy.content }}</p></details>
      <label class="account-check"><input v-model="privacyAgreed" required type="checkbox"> 개인정보처리방침에 동의합니다.</label>
      <div class="signup-actions">
        <button class="button primary" type="submit" :disabled="busy">가입하기</button>
        <button class="button" type="button" :disabled="busy" @click="cancel">취소</button>
      </div>
    </form>
    <template v-else>
      <button v-if="error" class="button" type="button" @click="loadSignup">다시 불러오기</button>
      <RouterLink :to="{ name: 'login' }">로그인으로 돌아가기</RouterLink>
    </template>
  </main>
</template>

<style scoped>
.signup-actions { display: flex; flex-wrap: wrap; gap: .6rem; }
</style>

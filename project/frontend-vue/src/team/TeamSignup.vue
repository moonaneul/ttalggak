<script setup lang="ts">
import { displayName, displayText } from "./display-label"
import PolicyAgreement from "./PolicyAgreement.vue"
import SignupPassword from './SignupPassword.vue'
import ProviderIcon from "./ProviderIcon.vue"
import { CircleCheck } from "lucide-vue-next"
import { computed, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from './auth-store'
import {
  ApiError, cancelSocialSignup, localSignup, registrationPolicy, socialSignup, socialStatus,
} from './change-api'

const props = defineProps<{ local: boolean }>()
const router = useRouter()
const auth = useAuthStore()
const loginId = ref('')
const password = ref('')
const loading = ref(true)
const status = ref<Awaited<ReturnType<typeof socialStatus>> | null>(null)
const policy = ref<Awaited<ReturnType<typeof registrationPolicy>> | null>(null)
const nickname = ref('')
const nicknameField = ref<HTMLInputElement>()
const nicknameError = ref('')
watch(nickname, () => { nicknameError.value = '' })
const termsAgreed = ref(false)
const privacyAgreed = ref(false)
const busy = ref(false)
const error = ref('')
const title = computed(() => props.local ? '일반 회원가입' :
  status.value?.pendingProvider === 'kakao' ? '카카오로 회원가입' :
  status.value?.pendingProvider === 'naver' ? '네이버로 회원가입' : '회원가입')

async function loadSignup() {
  // The shell remounts this page when the social signup establishes a session.
  // The original submit handler owns navigation after successful authentication.
  if (auth.member) return
  loading.value = true
  error.value = ''
  termsAgreed.value = privacyAgreed.value = false
  try {
    if (!props.local) {
      status.value = await socialStatus()
      if (!status.value.testSignupEnabled || !status.value.pendingProvider) {
        await router.replace({ name: 'login', query: { social: 'expired' } })
        return
      }
    }
    policy.value = await registrationPolicy()
  } catch {
    error.value = '가입 화면을 불러오지 못했어요. 다시 시도해 주세요.'
  } finally {
    loading.value = false
  }
}

watch(() => props.local, loadSignup, { immediate: true })

const confirmation = ref('')
async function submit() {
  if (props.local && password.value !== confirmation.value) {
    error.value = '비밀번호가 일치하지 않아요.'
    return
  }
  const docs = policy.value
  if (!docs || busy.value) return
  if (nickname.value.trim().length < 2 || nicknameError.value) {
    nicknameError.value ||= '닉네임을 공백 제외 2자 이상 입력해 주세요.'
    nicknameField.value?.focus()
    return
  }
  if (!termsAgreed.value || !privacyAgreed.value) return
  if (props.local && ([...password.value].length < 12 || new TextEncoder().encode(password.value).length > 72)) {
    error.value = [...password.value].length < 12 ? '비밀번호는 12자 이상 입력해 주세요.' : '비밀번호가 너무 길어요. 조금 줄여 주세요.'
    return
  }
  busy.value = true
  error.value = ''
  try {
    if (props.local) {
      await localSignup(loginId.value, password.value, nickname.value.trim(), docs.terms.version, docs.privacy.version)
      await router.replace({ name: 'login', query: { registered: '1' } })
      return
    }
    await socialSignup(nickname.value.trim(), docs.terms.version,
      docs.privacy.version, termsAgreed.value, privacyAgreed.value)
    await auth.resumeSocialLogin()
    await router.replace({ name: 'mypage' })
  } catch (cause) {
    const code = cause instanceof ApiError ? cause.code : ''
    if (code === 'NICKNAME_TAKEN' || code === 'SOCIAL_SIGNUP_CONFLICT') {
      nicknameError.value = code === 'NICKNAME_TAKEN'
        ? '이미 사용 중인 닉네임이에요. 인증과 약관 동의는 그대로 두고 닉네임만 바꿔 주세요.'
        : '가입을 마치지 못했어요. 닉네임을 바꿔 다시 시도해 주세요. 이미 가입했다면 같은 소셜 계정으로 로그인해 주세요.'
      nicknameField.value?.focus()
      return
    }
    if (code === 'POLICY_VERSION_CHANGED') {
      termsAgreed.value = privacyAgreed.value = false
      policy.value = await registrationPolicy().catch(() => null)
    }
    if (code === 'ALREADY_AUTHENTICATED') {
      await router.replace({ name: 'mypage' })
      return
    }
    if (['SOCIAL_SIGNUP_EXPIRED', 'SOCIAL_ACCOUNT_EXISTS'].includes(code)) {
      await router.replace({ name: 'login', query: { social: code === 'SOCIAL_SIGNUP_EXPIRED' ? 'expired' : 'already_registered' } })
      return
    }
    error.value = ({
      ACCOUNT_CONFLICT: '이미 사용 중인 아이디 또는 닉네임이에요.',
      POLICY_VERSION_CHANGED: '약관이 바뀌었어요. 새 약관을 확인해 주세요.',
      CSRF_INVALID: '가입 요청을 확인하지 못했어요. 화면을 새로고침하고 다시 시도해 주세요.',
      SOCIAL_CONSENT_REQUIRED: '이용약관과 개인정보처리방침에 모두 동의해 주세요.',
      VALIDATION_FAILED: props.local ? '아이디와 비밀번호, 닉네임이 입력 조건에 맞는지 확인해 주세요.'
        : '닉네임은 앞뒤 공백 없이 2~20자로 입력해 주세요.',
      DATABASE_UNAVAILABLE: '서버 오류로 가입 정보를 저장하지 못했어요.',
      INTERNAL_ERROR: '서버에서 가입 요청을 처리하지 못했어요.',
    } as Record<string, string>)[code] ?? '가입 요청 결과를 확인하지 못했어요. 잠시 후 다시 시도해 주세요.'
  } finally {
    busy.value = false
  }
}

async function cancel() {
  busy.value = true
  try {
    if (!props.local) await cancelSocialSignup()
    await router.replace({ name: 'login' })
  } catch {
    error.value = '가입을 취소하지 못했어요. 다시 시도해 주세요.'
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <div class="account-page">
    <h1 class="provider-title"><ProviderIcon v-if="!local && status?.pendingProvider" :provider="status.pendingProvider" />{{ displayText(title) }}
      <span v-if="!local && status?.pendingProvider"><CircleCheck :size="15" /> 인증 완료</span></h1>
    <p v-if="error" class="account-error" role="alert">{{ error }}</p>
    <p v-if="loading" role="status">가입 화면을 준비하고 있어요.</p>
    <form v-else-if="policy && (local || status?.pendingProvider)" class="account-panel" @submit.prevent="submit">

      <template v-if="local">
        <label>아이디
          <input v-model="loginId" required pattern="[a-z0-9_]{4,20}" autocomplete="username"
            aria-describedby="signup-id-help">
        </label>
        <small id="signup-id-help">영문 소문자, 숫자, 밑줄로 4~20자</small>
        <SignupPassword v-model="password" v-model:confirm="confirmation" />
      </template>
      <label>딸깍 닉네임
        <input ref="nicknameField" v-model="nickname" :aria-invalid="!!nicknameError" required minlength="2" maxlength="20" autocomplete="nickname"
          :aria-describedby="nicknameError ? 'nickname-error' : 'signup-nickname-help'">
      </label>
      <p v-if="nicknameError" id="nickname-error" class="account-error" role="alert">{{ displayName(nicknameError) }}</p>
      <small id="signup-nickname-help" class="signup-note">2~20자 · 공고와 프로젝트에 공개</small>
      <PolicyAgreement v-model="termsAgreed" title="이용약관" :content="policy.terms.content" consent="이용약관에 동의합니다." />
      <PolicyAgreement v-model="privacyAgreed" title="개인정보처리방침" :content="policy.privacy.content" consent="개인정보처리방침에 동의합니다." />
      <div class="signup-actions">
        <button class="button primary" type="submit" :disabled="busy || (local && (!confirmation || confirmation !== password))">가입하기</button>
        <button class="button" type="button" :disabled="busy" @click="cancel">취소</button>
      </div>
    </form>
    <template v-else>
      <button v-if="error" class="button" type="button" @click="loadSignup">다시 불러오기</button>
      <RouterLink :to="{ name: 'login' }">로그인으로 돌아가기</RouterLink>
    </template>
  </div>
</template>

<style scoped>
.signup-note { margin: 0; color: var(--muted); }
.signup-actions { display: flex; flex-wrap: wrap; gap: .6rem; }
.provider-title,.provider-title span { display:flex; flex-wrap:wrap; align-items:center; gap:10px; }
.provider-title span { margin-left:auto; background:#def8ed; color:#136649; padding:7px 11px; border-radius:20px; font-size:14px; gap:6px; }
.team-app .signup-actions { flex-direction:row-reverse; justify-content:flex-start; margin-top:10px; }
</style>

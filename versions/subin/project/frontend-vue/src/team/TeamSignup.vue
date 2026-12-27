<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import PasswordField from './PasswordField.vue'
import { useRoute, useRouter } from 'vue-router'
import { nextQuery, returnPath } from './navigation'
import { useAuthStore } from './auth-store'
import {
  ApiError, cancelSocialSignup, localSignup, registrationPolicy, socialSignup, socialStatus,
} from './change-api'

const props = defineProps<{ local: boolean }>()
const router = useRouter()
const route = useRoute()
const continuation = computed(() => nextQuery(router, route.query.next))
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
  loading.value = true
  error.value = ''
  termsAgreed.value = privacyAgreed.value = false
  try {
    if (!props.local) {
      status.value = await socialStatus()
      if (!status.value.testSignupEnabled || !status.value.pendingProvider) {
        await router.replace({ name: 'login', query: { ...continuation.value, social: 'expired' } })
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

async function submit() {
  const docs = policy.value
  if (!docs || busy.value) return
  if (nickname.value.trim().length < 2 || nicknameError.value) {
    nicknameError.value ||= '닉네임은 앞뒤 공백 없이 2~20자로 입력해 주세요.'
    nicknameField.value?.focus()
    return
  }
  if (!termsAgreed.value || !privacyAgreed.value) return
  if (props.local && ([...password.value].length < 12 || new TextEncoder().encode(password.value).length > 72)) {
    error.value = '비밀번호는 12자 이상, UTF-8 기준 72바이트 이하로 입력해 주세요.'
    return
  }
  busy.value = true
  error.value = ''
  try {
    if (props.local) {
      await localSignup(loginId.value, password.value, nickname.value.trim(), docs.terms.version, docs.privacy.version)
      await router.replace({ name: 'login', query: { ...continuation.value, registered: '1' } })
      return
    }
    await socialSignup(nickname.value.trim(), docs.terms.version,
      docs.privacy.version, termsAgreed.value, privacyAgreed.value)
    await auth.resumeSocialLogin()
    await router.replace(returnPath(router, route.query.next) ?? '/mypage')
  } catch (cause) {
    const code = cause instanceof ApiError ? cause.code : ''
    if (code === 'NICKNAME_TAKEN' || code === 'SOCIAL_SIGNUP_CONFLICT') {
      nicknameError.value = code === 'NICKNAME_TAKEN'
        ? '이미 사용 중인 닉네임이에요. 인증과 약관 동의는 유지돼요. 닉네임만 바꿔서 다시 가입해 주세요.'
        : '가입이 완료되지 않았어요. 닉네임을 바꿔 다시 시도하거나 이미 가입했다면 같은 소셜 계정으로 로그인해 주세요.'
      nicknameField.value?.focus()
      return
    }
    if (code === 'POLICY_VERSION_CHANGED') {
      termsAgreed.value = privacyAgreed.value = false
      policy.value = await registrationPolicy().catch(() => null)
    }
    if (code === 'ALREADY_AUTHENTICATED') {
      await router.replace(returnPath(router, route.query.next) ?? '/mypage')
      return
    }
    if (['SOCIAL_SIGNUP_EXPIRED', 'SOCIAL_ACCOUNT_EXISTS'].includes(code)) {
      await router.replace({ name: 'login', query: { ...continuation.value, social: code === 'SOCIAL_SIGNUP_EXPIRED' ? 'expired' : 'already_registered' } })
      return
    }
    error.value = ({
      ACCOUNT_CONFLICT: '이미 사용 중인 아이디 또는 닉네임이에요.',
      POLICY_VERSION_CHANGED: '약관이 바뀌었어요. 바뀐 내용을 확인해 주세요.',
      CSRF_INVALID: '가입 요청을 확인하지 못했어요. 화면을 새로고침하고 다시 시도해 주세요.',
      SOCIAL_CONSENT_REQUIRED: '이용약관과 개인정보처리방침에 모두 동의해 주세요.',
      VALIDATION_FAILED: props.local ? '아이디, 비밀번호와 닉네임 입력 조건을 확인해 주세요.'
        : '닉네임은 앞뒤 공백 없이 2~20자로 입력해 주세요.',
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
    if (!props.local) await cancelSocialSignup()
    await router.replace({ name: 'login', query: continuation.value })
  } catch {
    error.value = '가입 취소 요청을 완료하지 못했어요. 다시 시도해 주세요.'
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <section class="account-page social-registration">
    <h1>{{ title }}</h1>
    <p v-if="error" class="account-error" role="alert">{{ error }}</p>
    <p v-if="loading" role="status">가입 화면을 준비하고 있어요.</p>
    <form v-else-if="policy && (local || status?.pendingProvider)" class="account-panel" @submit.prevent="submit">
      <p class="signup-note">
        {{ local ? '아이디와 비밀번호로 로그인해요.'
          : '소셜 인증을 마쳤어요. 아래에서 가입을 완료하면 다음 로그인부터 닉네임을 다시 입력할 필요가 없어요.' }}
        개발자 프로필은 가입 후 따로 등록할 수 있어요.
      </p>
      <template v-if="local">
        <label>아이디
          <input v-model="loginId" required pattern="[a-z0-9_]{4,20}" autocomplete="username"
            aria-describedby="signup-id-help">
        </label>
        <small id="signup-id-help">영문 소문자, 숫자, 밑줄을 사용해 4~20자로 입력해 주세요.</small>
        <PasswordField v-model="password" label="비밀번호" field-id="signup-password"
          minlength="12" autocomplete="new-password" aria-describedby="signup-password-help" />
        <small id="signup-password-help">12자 이상으로 입력해 주세요. 한글 한 글자는 보통 3바이트이며 전체는 72바이트까지 가능해요.</small>
      </template>
      <label>딸깍 닉네임
        <input ref="nicknameField" v-model="nickname" :aria-invalid="!!nicknameError" required minlength="2" maxlength="20" autocomplete="nickname"
          :aria-describedby="nicknameError ? 'nickname-error' : 'signup-nickname-help'">
      </label>
      <p v-if="nicknameError" id="nickname-error" class="account-error" role="alert">{{ nicknameError }}</p>
      <small id="signup-nickname-help" class="signup-note">중복되지 않는 닉네임을 2~20자로 입력해 주세요. 공고와 프로젝트에서 다른 회원에게 보일 수 있어요.</small>
      <details><summary>이용약관 보기</summary><p>{{ policy.terms.content }}</p></details>
      <label class="account-check"><input v-model="termsAgreed" required type="checkbox"> 이용약관에 동의합니다.</label>
      <details><summary>개인정보처리방침 보기</summary><p>{{ policy.privacy.content }}</p></details>
      <label class="account-check"><input v-model="privacyAgreed" required type="checkbox"> 개인정보처리방침에 동의합니다.</label>
      <div class="signup-actions">
        <button class="button primary" type="submit" :disabled="busy">{{ busy ? '가입 중…' : '가입하기' }}</button>
        <button class="button" type="button" :disabled="busy" @click="cancel">취소</button>
      </div>
    </form>
    <template v-else>
      <button v-if="error" class="button" type="button" @click="loadSignup">다시 불러오기</button>
      <RouterLink class="text-link" :to="{ name: 'login', query: continuation }">로그인으로 돌아가기</RouterLink>
    </template>
  </section>
</template>

<style scoped>
.social-registration { width: min(100%, 620px); margin: 0 auto; }
.signup-note { margin: 0; color: var(--muted); }
.signup-actions { display: flex; flex-wrap: wrap; gap: .6rem; }
</style>

<script setup lang="ts">
import { nextTick, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { nextQuery } from '../navigation'
import { useAuthStore } from '../auth-store'
import TeamLogin from '../TeamLogin.vue'
import PasswordField from '../PasswordField.vue'
import { ApiError, publicGet, publicPost } from '../session-api-client'
import { errorMessage } from '../policy-api'
type Policy = { status: string; terms: { version: string; content: string }; privacy: { version: string; content: string } }
const policy = ref<Policy | null>(null), loginId = ref(''), nickname = ref(''), password = ref(''), agreeTerms = ref(false), agreePrivacy = ref(false), busy = ref(false), error = ref('')
const auth = useAuthStore(), router = useRouter()
const route = useRoute()
const loading = ref(false)
const loginField = ref<HTMLInputElement>()
const nicknameField = ref<HTMLInputElement>()
const passwordField = ref<InstanceType<typeof PasswordField>>()
const problem = ref<'login' | 'nickname' | 'password' | 'signup'>('signup')
function invalid(field: typeof problem.value, message: string) {
  problem.value = field
  error.value = message
}
function clear(field: typeof problem.value) {
  if (problem.value === field) error.value = ''
}
async function focusProblem() {
  await nextTick()
  if (problem.value === 'login') loginField.value?.focus()
  if (problem.value === 'nickname') nicknameField.value?.focus()
  if (problem.value === 'password') passwordField.value?.focus()
}
async function loadPolicy() {
  if (loading.value) return
  loading.value = true
  problem.value = 'signup'
  error.value = ''
  try { policy.value = await publicGet<Policy>('/registration-policy') }
  catch { error.value = '가입 안내를 불러오지 못했어요. 연결을 확인한 뒤 다시 불러오세요.' }
  finally { loading.value = false }
}
onMounted(loadPolicy)
async function submit() {
  if (busy.value || !policy.value || !agreeTerms.value || !agreePrivacy.value) return
  if (nickname.value.trim().length < 2 || nickname.value.trim() !== nickname.value) {
    invalid('nickname', '닉네임은 앞뒤 공백 없이 2~20자로 입력해 주세요.')
    return focusProblem()
  }
  if ([...password.value].length < 12 || new TextEncoder().encode(password.value).length > 72) {
    invalid('password', '비밀번호는 12자 이상, UTF-8 기준 72바이트 이하로 입력해 주세요.')
    return focusProblem()
  }
  busy.value = true
  error.value = ''
  try {
    await publicPost('/members', {
      loginId: loginId.value, nickname: nickname.value, password: password.value,
      termsVersion: policy.value.terms.version, privacyVersion: policy.value.privacy.version,
    })
    auth.notice = '가입했습니다. 로그인해 주세요.'
    await router.replace({ name: 'login', query: nextQuery(router, route.query.next) })
  } catch (e) {
    if (e instanceof ApiError && e.code === 'POLICY_VERSION_CHANGED') {
      agreeTerms.value = agreePrivacy.value = false
      policy.value = null
      await loadPolicy()
      if (policy.value) invalid('signup', '가입 안내가 바뀌었어요. 새 내용을 읽고 다시 동의해 주세요.')
    } else if (e instanceof ApiError && e.code === 'ACCOUNT_CONFLICT') {
      invalid('login', '이미 사용 중인 아이디 또는 닉네임이에요. 다른 값으로 바꿔 주세요.')
    } else {
      invalid('signup', e instanceof ApiError && e.status < 500 ? errorMessage(e) : '가입 결과를 확인하지 못했어요. 연결을 확인하거나 입력한 아이디로 로그인해 보세요.')
    }
  } finally {
    password.value = ''
    busy.value = false
    if (error.value) await focusProblem()
  }
}
</script>
<template>
  <section class="registration">
    <header class="page-head">
      <div>
        <h1>회원가입</h1>
        <p class="muted">계정 하나로 의뢰와 지원을 모두 할 수 있어요.</p>
      </div>
      <RouterLink :to="{ name: 'login', query: nextQuery(router, route.query.next) }" class="text-link">로그인으로 돌아가기</RouterLink>
    </header>
    <p v-if="policy?.status === 'DRAFT'" class="message">현재는 테스트용 가입 안내입니다. 실제 개인정보를 입력하지 마세요.</p>
    <form class="register-grid" :aria-busy="busy" @submit.prevent="submit">
      <section class="panel fields">
        <h2>계정 정보</h2>
        <div>
          <label>아이디<input ref="loginField" v-model="loginId" pattern="[a-z0-9_]{4,20}" maxlength="20"
            autocomplete="username" autocapitalize="none" spellcheck="false" placeholder="solip_tech" required
            :aria-invalid="!!error && problem === 'login'" :aria-describedby="error && problem === 'login' ? 'register-login-error' : 'registerpage-help-1'"
            @invalid="invalid('login', '영문 소문자, 숫자, 밑줄로 4~20자를 입력해 주세요.')" @input="clear('login')"></label>
          <p v-if="error && problem === 'login'" role="alert" id="register-login-error" class="account-error">{{ error }}</p>
          <small id="registerpage-help-1">영문 소문자, 숫자, 밑줄을 사용해 4~20자로 입력해 주세요. 가입 후에는 바꿀 수 없어요.</small>
        </div>
        <div>
          <label>닉네임<input ref="nicknameField" v-model="nickname" minlength="2" maxlength="20"
            autocomplete="nickname" placeholder="솔잎식당" required
            :aria-invalid="!!error && problem === 'nickname'" :aria-describedby="error && problem === 'nickname' ? 'register-nickname-error' : 'nickname-help'"
            @input="clear('nickname')"></label>
          <p v-if="error && problem === 'nickname'" id="register-nickname-error" role="alert" class="account-error">{{ error }}</p>
          <small id="nickname-help">공고와 프로젝트에서 상대방에게 보이는 이름이에요. 2~20자로 입력해 주세요.</small>
        </div>
        <div>
          <PasswordField ref="passwordField" v-model="password" field-id="register-password" label="비밀번호"
            minlength="12" maxlength="72" autocomplete="new-password" @input="clear('password')"
            :aria-invalid="!!error && problem === 'password'" :aria-describedby="error && problem === 'password' ? 'register-password-error' : 'registerpage-help-2'" />
          <p v-if="error && problem === 'password'" id="register-password-error" role="alert" class="account-error">{{ error }}</p>
          <small id="registerpage-help-2">12자 이상으로 입력해 주세요. 한글 한 글자는 보통 3바이트이며 전체는 72바이트까지 가능해요.</small>
        </div>
      </section>
      <section class="panel fields">
        <h2>약관과 개인정보</h2>
        <template v-if="policy">
          <div class="agreement">
            <details><summary>이용약관 읽기</summary><pre tabindex="0">{{ policy.terms.content }}</pre></details>
            <label class="check"><input v-model="agreeTerms" type="checkbox" required>이용약관에 동의합니다.</label>
          </div>
          <div class="agreement">
            <details><summary>개인정보 안내 읽기</summary><pre tabindex="0">{{ policy.privacy.content }}</pre></details>
            <label class="check"><input v-model="agreePrivacy" type="checkbox" required>개인정보 안내에 동의합니다.</label>
          </div>
        </template>
        <p v-else-if="loading" role="status">약관과 개인정보 안내를 불러오는 중…</p>
        <button v-else type="button" @click="loadPolicy">가입 안내 다시 불러오기</button>
        <p v-if="error && problem === 'signup'" class="error" role="alert">{{ error }}</p>
        <small v-if="policy" id="register-agree-help">두 항목에 모두 동의하면 가입할 수 있어요.</small>
        <button class="primary" :aria-describedby="policy ? 'register-agree-help' : undefined" :disabled="busy || !policy || !agreeTerms || !agreePrivacy">{{ busy ? '가입 중…' : '가입하기' }}</button>
      </section>
    </form>
    <TeamLogin mode="signup" />
  </section>
</template>

<style scoped>
.registration { max-width: 960px; margin-inline: auto; }
.register-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 20px; }
.registration .register-grid .panel { margin: 0; }
.agreement { border-bottom: 1px solid var(--line); padding-bottom: 8px; }
.agreement summary { padding-block: 10px; min-height: 44px; font-weight: 650; }
.registration .agreement .check { padding-block: 10px; cursor: pointer; min-height: 44px; }
.register-grid .account-error { margin: 6px 0 0; font-size: 14px; }
.register-grid [aria-invalid=true] { border-color: #a22b39; }
.registration .text-link { display: inline-flex; align-items: center; min-height: 44px; }
.register-grid .fields input:not([type=checkbox]) { min-height: 48px; font-size: 16px; }
.register-grid .error { margin: 0; }
.registration .message { margin-block: 0 18px; }
.register-grid small { display: block; margin-top: 6px; }
.register-grid .primary { min-height: 48px; font-size: 16px; }
.register-grid #register-agree-help { margin-top: auto; }
@media (max-width: 760px) {
  .register-grid { grid-template-columns: minmax(0, 1fr); gap: 14px; }
}
</style>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '../auth-store'
import { publicGet, publicPost } from '../session-api-client'
import { errorMessage } from '../policy-api'
type Policy = { status: string; terms: { version: string; content: string }; privacy: { version: string; content: string } }
const policy = ref<Policy | null>(null), loginId = ref(''), nickname = ref(''), password = ref(''), agreeTerms = ref(false), agreePrivacy = ref(false), busy = ref(false), error = ref('')
const auth = useAuthStore(), router = useRouter()
const loading = ref(false)
async function loadPolicy() {
  if (loading.value) return
  loading.value = true
  error.value = ''
  try { policy.value = await publicGet<Policy>('/registration-policy') }
  catch (e) { error.value = errorMessage(e) }
  finally { loading.value = false }
}
onMounted(loadPolicy)
async function submit() {
  if (busy.value || !policy.value || !agreeTerms.value || !agreePrivacy.value) return
  if (new TextEncoder().encode(password.value).length > 72) {
    error.value = '비밀번호는 UTF-8 기준 72바이트까지 입력할 수 있어요.'
    return
  }
  busy.value = true; error.value = ''
  try { await publicPost('/members', { loginId: loginId.value, nickname: nickname.value, password: password.value, termsVersion: policy.value.terms.version, privacyVersion: policy.value.privacy.version }); auth.notice = '가입했습니다. 로그인해 주세요.'; await router.replace('/login') }
  catch (e) { error.value = errorMessage(e) } finally { password.value = ''; busy.value = false }
}
</script>
<template>
  <section class="registration">
    <header class="page-head">
      <div>
        <h1>회원가입</h1>
        <p class="muted">계정 하나로 의뢰와 지원을 모두 할 수 있어요.</p>
      </div>
      <RouterLink to="/login" class="text-link">로그인으로 돌아가기</RouterLink>
    </header>
    <p v-if="error" role="alert" class="error">{{ error }}</p>
    <p v-if="policy?.status === 'DRAFT'" class="message">현재는 테스트용 가입 안내입니다. 실제 개인정보를 입력하지 마세요.</p>
    <form class="register-grid" @submit.prevent="submit">
      <section class="panel fields">
        <h2>계정 정보</h2>
        <div>
          <label>아이디<input v-model="loginId" pattern="[a-z0-9_]{4,20}" maxlength="20" autocomplete="username" required aria-describedby="registerpage-help-1"></label>
          <small id="registerpage-help-1">영문 소문자·숫자·밑줄 4~20자. 가입 후에는 바꿀 수 없어요.</small>
        </div>
        <label>닉네임<input v-model="nickname" minlength="2" maxlength="20" autocomplete="nickname" required></label>
        <div>
          <label>비밀번호<input v-model="password" type="password" minlength="12" maxlength="72" autocomplete="new-password" required aria-describedby="registerpage-help-2"></label>
          <small id="registerpage-help-2">12자 이상, UTF-8 기준 72바이트 이하</small>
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
        <button class="primary" :disabled="busy || !policy || !agreeTerms || !agreePrivacy">{{ busy ? '가입 중…' : '가입하기' }}</button>
      </section>
    </form>
  </section>
</template>

<style scoped>
.registration { max-width: 960px; margin-inline: auto; }
.register-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 20px; }
.registration .register-grid .panel { margin: 0; }
.agreement { border-bottom: 1px solid var(--line); padding-bottom: 16px; }
.agreement details { margin-bottom: 10px; }
.register-grid small { display: block; margin-top: 6px; }
.register-grid .primary { margin-top: auto; }
@media (max-width: 760px) {
  .register-grid { grid-template-columns: minmax(0, 1fr); gap: 14px; }
}
</style>

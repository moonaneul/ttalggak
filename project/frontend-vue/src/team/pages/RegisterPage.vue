<script setup lang="ts">
import TeamLogin from '../TeamLogin.vue'
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '../auth-store'
import { publicGet, publicPost } from '../session-api-client'
import { errorMessage } from '../policy-api'
type Policy = { status: string; terms: { version: string; content: string }; privacy: { version: string; content: string } }
const policy = ref<Policy | null>(null), loginId = ref(''), nickname = ref(''), password = ref(''), agreeTerms = ref(false), agreePrivacy = ref(false), busy = ref(false), error = ref('')
const auth = useAuthStore(), router = useRouter()
onMounted(async () => { try { policy.value = await publicGet<Policy>('/registration-policy') } catch (e) { error.value = errorMessage(e) } })
async function submit() {
  if (busy.value || !policy.value || !agreeTerms.value || !agreePrivacy.value) return
  busy.value = true; error.value = ''
  try { await publicPost('/members', { loginId: loginId.value, nickname: nickname.value, password: password.value, termsVersion: policy.value.terms.version, privacyVersion: policy.value.privacy.version }); auth.notice = '가입했습니다. 로그인해 주세요.'; await router.replace('/login') }
  catch (e) { error.value = errorMessage(e) } finally { password.value = ''; busy.value = false }
}
</script>
<template>
  <section class="auth-card panel"><h1>회원가입</h1><p class="muted">계정은 한 번만 만드세요. 가입 후 회원정보에서 카카오와 네이버를 모두 연결할 수 있어요.</p>
    <p v-if="error" role="alert" class="error">{{ error }}</p><p v-if="policy?.status === 'DRAFT'" class="message">현재는 테스트용 가입 안내입니다. 실제 개인정보를 입력하지 마세요.</p>
    <form class="fields" @submit.prevent="submit"><label>아이디<input v-model="loginId" pattern="[a-z0-9_]{4,20}" maxlength="20" autocomplete="username" required aria-describedby="registerpage-help-1"></label><small id="registerpage-help-1">영문 소문자·숫자·밑줄 4~20자. 가입 후에는 바꿀 수 없어요.</small><label>닉네임<input v-model="nickname" minlength="2" maxlength="20" required></label><label>비밀번호<input v-model="password" type="password" minlength="12" maxlength="72" autocomplete="new-password" required aria-describedby="registerpage-help-2"></label><small id="registerpage-help-2">12자 이상, UTF-8 기준 72바이트 이하</small>
      <template v-if="policy"><details><summary>이용약관 읽기</summary><pre>{{ policy.terms.content }}</pre></details><label class="check"><input v-model="agreeTerms" type="checkbox" required>이용약관에 동의합니다.</label><details><summary>개인정보 안내 읽기</summary><pre>{{ policy.privacy.content }}</pre></details><label class="check"><input v-model="agreePrivacy" type="checkbox" required>개인정보 안내에 동의합니다.</label></template>
      <button class="primary" :disabled="busy || !policy || !agreeTerms || !agreePrivacy">{{ busy ? '가입 중…' : '가입하기' }}</button>
    </form><TeamLogin mode="signup" /><RouterLink to="/login" class="text-link">로그인으로 돌아가기</RouterLink>
  </section>
</template>

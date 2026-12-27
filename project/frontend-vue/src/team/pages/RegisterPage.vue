<script setup lang="ts">
import PolicyAgreement from "../PolicyAgreement.vue"
import HelpTip from '../HelpTip.vue'
import SignupPassword from '../SignupPassword.vue'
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
const confirmation = ref('')
async function submit() {
  if (password.value !== confirmation.value) {
    error.value = '비밀번호가 일치하지 않아요.'
    return
  }
  if (busy.value || !policy.value || !agreeTerms.value || !agreePrivacy.value) return
  if ([...password.value].length < 12 || new TextEncoder().encode(password.value).length > 72) {
    error.value = [...password.value].length < 12 ? '비밀번호는 12자 이상 입력해 주세요.' : '비밀번호가 너무 길어요. 조금 줄여 주세요.'
    return
  }
  busy.value = true; error.value = ''
  try { await publicPost('/members', { loginId: loginId.value, nickname: nickname.value, password: password.value, termsVersion: policy.value.terms.version, privacyVersion: policy.value.privacy.version }); auth.notice = '가입을 마쳤어요. 로그인해 주세요.'; await router.replace('/login') }
  catch (e) { error.value = errorMessage(e) } finally { password.value = confirmation.value = ''; busy.value = false }
}
</script>
<template>
  <section class="auth-card panel"><h1><HelpTip label="소셜 계정"><template #anchor>회원가입</template>카카오 또는 네이버로 가입할 때는 별도 아이디와 비밀번호가 필요 없어요.</HelpTip></h1>
    <TeamLogin mode="signup" />
    <h2 class="local-signup-title">아이디로 가입</h2>
    <p v-if="error" role="alert" class="error">{{ error }}</p>
    <form class="fields" @submit.prevent="submit"><label>아이디<input v-model="loginId" pattern="[a-z0-9_]{4,20}" maxlength="20" autocomplete="username" required aria-describedby="registerpage-help-1"></label><small id="registerpage-help-1">영문 소문자·숫자·밑줄 4~20자 · 가입 후 변경 불가</small><label>닉네임<input v-model="nickname" minlength="2" maxlength="20" required></label><SignupPassword v-model="password" v-model:confirm="confirmation" />
      <template v-if="policy">
        <PolicyAgreement v-model="agreeTerms" title="이용약관" :content="policy.terms.content" consent="이용약관에 동의합니다." />
        <PolicyAgreement v-model="agreePrivacy" title="개인정보 수집·이용 안내" :content="policy.privacy.content" consent="개인정보 안내에 동의합니다." />
      </template>
      <button class="primary" :disabled="busy || !policy || !agreeTerms || !agreePrivacy || !confirmation || confirmation !== password">{{ busy ? '가입 중…' : '가입하기' }}</button>
    </form><RouterLink to="/login" class="text-link">로그인으로 돌아가기</RouterLink>
  </section>
</template>

<style scoped>
.local-signup-title { font-size:17px; margin:20px 0 12px; padding-top:20px; border-top:1px solid var(--border); }
</style>

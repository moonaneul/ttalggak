<script setup lang="ts">
import TeamLogin from '../TeamLogin.vue'
import { ref } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { useAuthStore } from '../auth-store'
import { errorMessage } from '../policy-api'
const auth = useAuthStore(), router = useRouter(), route = useRoute()
const id = ref(''), password = ref(''), error = ref(''), busy = ref(false)
function destination() {
  if (route.query.social === 'not_registered') return '/account'
  const next = route.query.next
  if (typeof next !== 'string' || !next.startsWith('/') || next.startsWith('//') || next.includes('\\')) return '/'
  const target = router.resolve(next)
  return target.name && target.meta.access !== 'guest' ? target.fullPath : '/'
}

async function submit() {
  if (busy.value) return
  busy.value = true; error.value = ''
  try { await auth.login(id.value.trim(), password.value); await router.replace(destination()) }
  catch (e) { error.value = errorMessage(e) }
  finally { password.value = ''; busy.value = false }
}
</script>
<template>
  <section class="auth-card panel">
    <h1>로그인</h1>
    <p v-if="auth.notice" role="status" class="message">{{ auth.notice }}</p>
    <p v-if="error" role="alert" class="error">{{ error }}</p>
    <form class="fields" @submit.prevent="submit">
      <label>아이디<input v-model="id" autocomplete="username" maxlength="20" required></label>
      <label>비밀번호<input v-model="password" type="password" autocomplete="current-password" required></label>
      <button class="primary" :disabled="busy">{{ busy ? '로그인 중…' : '로그인' }}</button>
    </form>
    <TeamLogin />
    <p class="muted">처음 이용하시나요? <RouterLink to="/register" class="text-link">회원가입</RouterLink></p>
  </section>
</template>

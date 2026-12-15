<script setup lang="ts">
import homeArt from '../../review/assets/home.webp'
import { CalendarDays } from 'lucide-vue-next'
import TeamLogin from '../TeamLogin.vue'
import { ref } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { useAuthStore } from '../auth-store'
import { errorMessage } from '../policy-api'
const auth = useAuthStore(), router = useRouter(), route = useRoute()
const id = ref(''), password = ref(''), error = ref(''), busy = ref(false)
async function submit() {
  if (busy.value) return
  busy.value = true; error.value = ''
  try {
    await auth.login(id.value.trim(), password.value)
    const next = route.query.next
    const target = typeof next === 'string' && next.startsWith('/') && !next.startsWith('//')
      && router.resolve(next).matched.some(record => !record.meta.public && record.name !== undefined) ? next : '/'
    await router.replace(route.query.social === 'not_registered' ? '/account' : target)
  }
  catch (e) { error.value = errorMessage(e) }
  finally { password.value = ''; busy.value = false }
}
</script>
<template>
  <div class="signin-layout">
    <div class="signin-scene">
      <p class="eyebrow">소규모 웹사이트 외주</p>
      <h2>처음 약속한 내용부터<br>마지막 검수까지</h2>
      <figure>
        <img :src="homeArt" width="640" height="398" alt="레스토랑에서 노트북을 확인하는 사장님">
        <figcaption><CalendarDays :size="20" aria-hidden="true"/> 레스토랑 메뉴·예약 웹사이트 <span>의뢰 예시</span></figcaption>
      </figure>
    </div>
    <section class="auth-card panel">
    <p class="eyebrow">반가워요</p><h1>내 작업을 이어가세요</h1><p class="muted">공고부터 계약, 검수까지 한곳에서 확인하세요.</p>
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
  </div>
</template>

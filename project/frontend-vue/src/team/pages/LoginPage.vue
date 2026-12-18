<script setup lang="ts">
import homeArt from '../../review/assets/home.webp'
import { CalendarDays } from 'lucide-vue-next'
import TeamLogin from '../TeamLogin.vue'
import PasswordField from '../PasswordField.vue'
import { ApiError } from '../session-api-client'
import { nextTick, ref } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { useAuthStore } from '../auth-store'
import { errorMessage } from '../policy-api'
import { dashboard, nextQuery, returnPath } from '../navigation'
const auth = useAuthStore(), router = useRouter(), route = useRoute()
const id = ref(''), password = ref(''), error = ref(''), busy = ref(false)
const adminEntry = typeof route.query.next === 'string' && /^\/admin(?:\/|\?|$)/.test(route.query.next)
const passwordField = ref<InstanceType<typeof PasswordField>>()
async function submit() {
  if (busy.value) return
  busy.value = true; error.value = ''
  try {
    await auth.login(id.value.trim(), password.value)
    const type = auth.member?.accountType
    const target = returnPath(router, route.query.next)
    const adminTarget = target && router.resolve(target).meta.adminOnly ? target : '/admin'
    await router.replace(type === 'ADMIN' ? adminTarget :
      route.query.social === 'not_registered' ? '/account' : target ?? dashboard(type))
  }
  catch (e) {
    error.value = e instanceof ApiError && e.status < 500 ? errorMessage(e) : '로그인 서버에 연결하지 못했어요. 잠시 후 비밀번호를 다시 입력해 주세요.'
    await nextTick()
    passwordField.value?.focus()
  }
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
      <h1>내 작업을 이어가세요</h1>
      <p v-if="adminEntry" class="muted">관리자 계정으로 로그인하면 관리 화면으로 이동해요. 일반 회원으로 로그인하면 내 작업이 열려요.</p>
      <p v-else-if="returnPath(router, route.query.next)" class="muted">로그인하면 방금 선택한 화면으로 돌아가요.</p>
      <p v-else class="muted">공고부터 계약, 검수까지 한곳에서 확인하세요.</p>
      <p v-if="auth.notice && !error" role="status" class="message">{{ auth.notice }}</p>
      <form class="fields" :aria-busy="busy" @submit.prevent="submit">
        <label>아이디<input v-model="id" autocomplete="username" autocapitalize="none" spellcheck="false" maxlength="20" required></label>
        <PasswordField ref="passwordField" v-model="password" label="비밀번호" field-id="signin-password"
          :aria-describedby="error ? 'signin-error' : undefined" autocomplete="current-password" />
        <p v-if="error" id="signin-error" role="alert" class="error">{{ error }}</p>
        <button class="primary" :disabled="busy">{{ busy ? '로그인 중…' : '로그인' }}</button>
      </form>
      <TeamLogin />
      <p class="join muted">처음 이용하시나요? <RouterLink :to="{ name: 'local-signup', query: nextQuery(router, route.query.next) }" class="text-link">회원가입</RouterLink></p>
      <RouterLink v-if="!adminEntry" to="/admin" class="admin-entry">관리자 로그인</RouterLink>
    </section>
  </div>
</template>

<style scoped>
.signin-layout .auth-card :is(.error,.message) { margin: 0; }
.admin-entry { display:flex; justify-content:center; align-items:center; min-height:44px; font-size:14px; color:#52647e; }
.signin-layout .auth-card .join { display: flex; align-items: center; justify-content: center; flex-wrap: wrap; gap: 8px; }
.join .text-link { display: inline-flex; align-items: center; min-height: 44px; padding-inline: 4px; }
.signin-layout .auth-card .fields input { min-height: 48px; font-size: 16px; }
.signin-layout .auth-card .fields .primary { min-height: 48px; font-size: 16px; }
.signin-scene figcaption { flex-wrap: wrap; }
@media (max-width: 480px) {
  .signin-layout .auth-card.panel { padding: 22px 18px 14px; }
}
</style>

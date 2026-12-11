<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import { socialStatus } from './change-api'
import { ApiError, mutate, request } from './session-api-client'

defineProps<{ passwordRequired: boolean }>()
const titles = { kakao: '카카오', naver: '네이버' }
type Provider = keyof typeof titles
type Links = { linked: Provider[]; pendingProvider: Provider | null; confirmationId: string | null }
const route = useRoute()
const available = ref<Provider[]>([])
const state = ref<Links | null>(null)
const pending = computed(() => state.value?.pendingProvider)
const selected = ref<Provider | null>(null)
const password = ref(''), busy = ref(false), error = ref(''), notice = ref('')
async function load() {
  const status = await socialStatus()
  available.value = (['kakao', 'naver'] as const).filter(p => status[p === 'kakao' ? 'kakaoEnabled' : 'naverEnabled'])
  state.value = await request<Links>('/social/links')
}
onMounted(async () => {
  try {
    await load()
    if (route.query.link && !pending.value) notice.value = '연결 대기 중인 인증이 없어요. 연결 상태를 확인해 주세요.'
  } catch { error.value = '로그인 수단을 조회하지 못했습니다. 페이지를 새로고침해 주세요.' }
})
async function submit(action: 'start' | 'confirm' | 'cancel') {
  if (busy.value) return
  busy.value = true
  error.value = notice.value = ''
  try {
    if (action === 'start' && selected.value) {
      const provider = selected.value
      await mutate('/social/links/start', 'POST', { provider, password: password.value || null })
      window.location.assign('/api/v1/social/authorization/' + provider + '?intent=link')
      return
    }
    if (action === 'confirm' && state.value?.confirmationId) {
      await mutate('/social/links', 'POST', { confirmationId: state.value.confirmationId, agreed: true })
      notice.value = '로그인 수단을 연결했어요. 다음부터 같은 계정으로 로그인할 수 있어요.'
    } else if (action === 'cancel') {
      await mutate('/social/links/pending', 'DELETE')
      notice.value = '연결을 취소했어요.'
    }
    await load()
  } catch (cause) {
    error.value = cause instanceof ApiError ? cause.message : '연결 결과를 확인하지 못했어요. 다시 조회해 주세요.'
    if (action !== 'start') await load().catch(() => { state.value = null })
  } finally { password.value = ''; busy.value = false }
}
</script>
<template>
  <section class="panel fields" aria-labelledby="social-title">
    <h2 id="social-title">로그인 수단</h2>
    <p class="muted">하나의 회원정보와 프로젝트를 그대로 사용해요. 다른 회원의 계정과 기록은 합쳐지지 않아요.</p>
    <p v-if="error" role="alert" class="error">{{ error }}</p>
    <p v-if="notice" role="status" class="message">{{ notice }}</p>
    <template v-if="state">
      <p>연결된 소셜 계정　{{ state.linked.map(p => titles[p]).join(', ') || '없음' }}</p>
      <template v-if="pending">
        <p>{{ titles[pending] }} 인증을 마쳤어요. 본인 계정이 맞으면 연결해 주세요. 로그인에 필요한 제공자와 회원 식별자를 저장합니다.</p>
        <div class="choices">
          <button class="primary" :disabled="busy" @click="submit('confirm')">동의하고 {{ titles[pending] }} 연결</button>
          <button :disabled="busy" @click="submit('cancel')">연결 취소</button>
        </div>
      </template>
      <form v-else-if="selected" class="fields" @submit.prevent="submit('start')">
        <label v-if="passwordRequired">연결 확인용 비밀번호<input v-model="password" type="password" autocomplete="current-password" required maxlength="72"></label>
        <p v-else>기존 소셜 계정으로 로그인한 뒤 5분 이내에 시작해 주세요.</p>
        <div class="choices">
          <button class="primary" :disabled="busy">{{ titles[selected] }} 인증하기</button>
          <button type="button" :disabled="busy" @click="selected = null; password = ''; error = ''">취소</button>
        </div>
      </form>
      <div v-else class="choices">
        <template v-for="p in available" :key="p">
          <button v-if="!state.linked.includes(p)" :disabled="busy" @click="selected = p">{{ titles[p] }} 연결</button>
        </template>
        <small v-if="!available.length">현재 서버에서는 소셜 계정 연결을 사용할 수 없어요.</small>
      </div>
    </template>
  </section>
</template>
<style scoped>
.choices { display:flex; flex-wrap:wrap; gap:.7rem }
</style>

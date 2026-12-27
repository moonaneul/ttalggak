<script setup lang="ts">
import { displayText } from "./display-label"
import { computed, onMounted, ref } from 'vue'
import ProviderIcon from './ProviderIcon.vue'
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
  } catch { error.value = '연결한 계정을 불러오지 못했어요. 새로고침해 주세요.' }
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
      notice.value = '계정을 연결했어요.'
    } else if (action === 'cancel') {
      await mutate('/social/links/pending', 'DELETE')
      notice.value = '연결을 취소했어요.'
    }
    await load()
  } catch (cause) {
    error.value = cause instanceof ApiError ? cause.message : '계정이 연결됐는지 다시 확인해 주세요.'
    if (action !== 'start') await load().catch(() => { state.value = null })
  } finally { password.value = ''; busy.value = false }
}
</script>
<template>
  <section class="panel fields" aria-labelledby="social-title">
    <h2 id="social-title">소셜 계정 연결</h2>
    <p v-if="error" role="alert" class="error">{{ error }}</p>
    <p v-if="notice" role="status" class="message">{{ notice }}</p>
    <template v-if="state">
      <template v-if="pending">
        <p>{{ displayText(titles[pending]) }} 인증 완료 · 본인 계정인지 확인하세요. 연결하면 서비스 이름과 회원 식별자를 저장해요.</p>
        <div class="choices">
          <button class="primary" :disabled="busy" @click="submit('confirm')">동의하고 {{ displayText(titles[pending]) }} 연결</button>
          <button :disabled="busy" @click="submit('cancel')">연결 취소</button>
        </div>
      </template>
      <form v-else-if="selected" class="fields" @submit.prevent="submit('start')">
        <label v-if="passwordRequired">연결 확인용 비밀번호<input v-model="password" type="password" autocomplete="current-password" required maxlength="72"></label>
        <p v-else>기존 소셜 계정으로 로그인한 뒤 5분 이내에 시작해 주세요.</p>
        <div class="choices">
          <button class="primary" :disabled="busy">{{ displayText(titles[selected]) }} 인증하기</button>
          <button type="button" :disabled="busy" @click="selected = null; password = ''; error = ''">취소</button>
        </div>
      </form>
      <div v-else class="providers">
        <div v-for="p in Array.from(new Set([...state.linked, ...available]))" :key="p">
          <ProviderIcon :provider="p" /><strong>{{ displayText(titles[p]) }}</strong>
          <span v-if="state.linked.includes(p)" class="badge" data-state="COMPLETE">연결됨</span>
          <button v-else :aria-label="titles[p] + ' 연결'" :disabled="busy" @click="selected = p">연결</button>
        </div>
        <small v-if="!available.length && !state.linked.length">연결 가능한 계정이 없어요.</small>
      </div>
    </template>
  </section>
</template>
<style scoped>
.providers > div { display:grid; grid-template-columns:32px 1fr auto; align-items:center; gap:12px; min-height:64px; border-top:1px solid var(--border); }
.choices button { display:flex; flex-wrap:wrap; align-items:center; gap:10px; }
.choices { display:flex; flex-wrap:wrap; gap:.7rem }
</style>

<script setup lang="ts">
import { onMounted, provide, ref, watch } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { useAuthStore } from './auth-store'
import { publicGet, type LogoutScope } from './session-api-client'
import { errorMessage } from './policy-api'
const auth = useAuthStore(), router = useRouter(), route = useRoute(), logoutDialog = ref<HTMLDialogElement>(), scope = ref<LogoutScope | ''>(''), busy = ref(false), testEnvironment = ref(false)
provide('testEnvironment', testEnvironment)
const links = [{ to: '/', text: '내 작업' }, { to: '/mypage', text: '마이페이지' }, { to: '/intake', text: '의뢰와 초대' }, { to: '/recruitment', text: '공고 탐색' }, { to: '/applications', text: '내 지원' }, { to: '/requests', text: '받은 지원 요청' }, { to: '/profile', text: '개발자 프로필' }, { to: '/postings', text: '내 공고' }, { to: '/notifications', text: '알림' }, { to: '/account', text: '회원정보' }, { to: '/change', text: '계약·검수' }]
function openLogout() { scope.value = ''; logoutDialog.value?.showModal() }
async function logout() { if (!scope.value || busy.value) return; busy.value = true; try { await auth.logout(scope.value); logoutDialog.value?.close() } catch (e) { auth.notice = '서버의 로그아웃을 확인하지 못했습니다. ' + errorMessage(e) } finally { busy.value = false; await router.replace('/login') } }
watch(() => auth.member, member => { if (!member && !route.meta.public) void router.replace('/login') })
onMounted(async () => { try { testEnvironment.value = (await publicGet<{ status: string }>('/registration-policy')).status === 'DRAFT' } catch { /* login view handles network errors */ } })
</script>
<template>
  <div class="team-app"><a class="skip" href="#team-content">본문으로 건너뛰기</a><div v-if="testEnvironment" class="environment-note">통합 검증 환경입니다. 합성 계정과 테스트 자료로 이용해 주세요.</div>
    <header class="app-header"><RouterLink to="/" class="brand"><span class="brand-symbol" aria-hidden="true">✦</span>딸깍</RouterLink><div class="header-actions"><span v-if="auth.member" class="member-name">{{ auth.member.nickname }}님</span><button v-if="auth.member" @click="openLogout">로그아웃</button><RouterLink v-else to="/login" class="text-link">로그인</RouterLink></div></header>
    <div class="app-layout" :class="{ anonymous: !auth.member }"><nav v-if="auth.member" class="app-nav" aria-label="주요 메뉴"><p class="nav-label">나의 딸깍</p><RouterLink v-for="link in links" :key="link.to" :to="link.to" :class="{ current: route.path === link.to || link.to === '/postings' && route.path.startsWith('/postings/') }">{{ link.text }}</RouterLink><p class="nav-caption">약속한 조건을 확인하고<br>함께 다음 단계로 나아가요.</p></nav><main id="team-content" class="app-content" tabindex="-1"><RouterView :key="route.fullPath" /></main></div>
    <dialog ref="logoutDialog" class="modal" aria-labelledby="logout-title" @cancel="busy && $event.preventDefault()"><div class="page-head"><h2 id="logout-title">로그아웃 범위 선택</h2><button :disabled="busy" @click="logoutDialog?.close()" aria-label="닫기">닫기</button></div><form class="fields" @submit.prevent="logout"><p>어디에서 로그아웃할지 선택해 주세요.</p><label class="radio-option"><input v-model="scope" type="radio" value="CURRENT" name="logout-scope" required><span><strong>이 로그인에서만</strong><small>다른 기기의 로그인은 유지합니다.</small></span></label><label class="radio-option"><input v-model="scope" type="radio" value="ALL" name="logout-scope" required><span><strong>모든 로그인에서</strong><small>다른 기기에서도 다시 로그인해야 합니다.</small></span></label><button class="primary" :disabled="busy || !scope">{{ busy ? '로그아웃 중…' : '선택한 범위에서 로그아웃' }}</button></form></dialog>
  </div>
</template>

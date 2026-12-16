<script setup lang="ts">
import { ShieldCheck, ArrowRight } from 'lucide-vue-next'
import { useAuthStore } from '../auth-store'
const auth = useAuthStore()
</script>

<template>
  <section v-if="auth.member?.accountType === 'ADMIN'" class="admin-page">
    <div>
      <p class="eyebrow"><ShieldCheck :size="19" aria-hidden="true" /> 운영 관리자</p>
      <h1>관리자 홈</h1>
      <p class="muted">{{ auth.member.nickname }}님은 관리자 계정으로 로그인했습니다.</p>
    </div>
    <section class="panel">
      <h2>공개 공고 확인</h2>
      <p>모집 중인 공고를 검색하고 방문자에게 보이는 내용을 확인하세요.</p>
      <RouterLink class="button primary" to="/recruitment">공고 확인하기 <ArrowRight :size="17" aria-hidden="true" /></RouterLink>
    </section>
    <section class="panel">
      <h2>신고 및 이용 제한</h2>
      <p>현재 버전에서는 신고 목록 조회와 이용 제한 처리를 지원하지 않습니다.</p>
      <p class="muted">관리자 계정으로 개인 계약이나 견적을 열람하거나 당사자 대신 거래할 수 없습니다.</p>
    </section>
  </section>
</template>

<style scoped>
.admin-page { display:grid; gap:20px; max-width:860px; margin-inline:auto; }
.admin-page .eyebrow { display:flex; gap:6px; align-items:center; }
.admin-page .panel { display:grid; justify-items:start; gap:12px; }
.admin-page .panel :is(h2,p) { margin:0; }
.admin-page p { overflow-wrap:anywhere; line-height:1.7; }
</style>

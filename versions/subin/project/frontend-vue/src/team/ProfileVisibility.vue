<script setup lang="ts">
import { computed, inject, ref } from 'vue'
import { Eye, EyeOff } from 'lucide-vue-next'

defineProps<{ issue: string; editing: boolean; policy: { publicNotice: string; recommendationNotice: string } }>()
const isPublic = defineModel<boolean>('isPublic', { required: true })
const matchingOptIn = defineModel<boolean>('matchingOptIn', { required: true })
const available = defineModel<boolean>('available', { required: true })
const demo = inject('testEnvironment', ref(false))
const visible = computed(() => isPublic.value && matchingOptIn.value)
</script>

<template>
  <section class="privacy-fields" aria-labelledby="profile-settings">
    <h3 id="profile-settings">공개와 추천 설정</h3>
    <div>
      <label class="account-check"><input v-model="isPublic" type="checkbox" aria-describedby="public-note">프로필 공개</label>
      <p id="public-note">아래의 AI 추천 참여도 함께 켜면 로그인한 다른 회원에게 소개, 기술, 프로젝트와 포트폴리오 링크가 보여요.</p>
    </div>
    <div>
      <label class="account-check"><input v-model="matchingOptIn" type="checkbox" aria-describedby="matching-note">AI 추천 참여</label>
      <p id="matching-note">의뢰 내용에 맞는 개발자를 찾을 때 AI가 내 프로필과 작업 경험을 참고해요.</p>
    </div>
    <div>
      <label class="account-check"><input v-model="available" type="checkbox" aria-describedby="work-note">새 작업 가능</label>
      <p id="work-note">새 의뢰를 받을 수 있을 때 선택하세요. 추천 후보가 되려면 세 항목을 모두 켜고 계정에 거래 제한이 없어야 해요.</p>
    </div>
    <p role="status" class="privacy-state">
      <component :is="visible ? Eye : EyeOff" :size="18" aria-hidden="true"/>
      <span v-if="editing">프로필을 저장하려면 작업 경험을 먼저 저장하거나 편집을 취소해 주세요.</span>
      <span v-else-if="issue">{{ issue }}</span>
      <span v-else>
        <strong>{{ visible ? '저장하면 다른 회원이 조회할 수 있어요.' : '저장하면 다른 회원에게 보이지 않아요.' }}</strong>
        <template v-if="!visible">프로필을 공개하려면 프로필 공개와 AI 추천 참여를 모두 켜 주세요.</template>
        <template v-else-if="demo">공개된 후기와 태그도 함께 보여요.</template>
      </span>
    </p>
    <details><summary>프로필 공개 및 AI 추천 안내</summary>
      <p>{{ policy.publicNotice }}</p><p>{{ policy.recommendationNotice }}</p>
    </details>
  </section>
</template>

<style scoped>
.privacy-fields { display:grid; gap:12px; min-width:0; align-self:start; padding:18px 22px; border-radius:12px; background:#f5f8fd; }
.privacy-fields h3, .privacy-fields p { margin:0; }
.privacy-fields h3 { font-size:18px; }
.privacy-fields p { color:var(--muted); font-size:14px; line-height:1.55; text-wrap:pretty; }
.privacy-fields .account-check { align-items:center; min-height:36px; gap:9px; font-size:16px; font-weight:650; cursor:pointer; }
.privacy-fields input { margin:0; width:19px; height:19px; accent-color:var(--blue); }
.privacy-fields > div p { padding-left:28px; }
.privacy-fields .privacy-state { display:flex; align-items:flex-start; gap:9px; padding-top:14px; border-top:1px solid var(--line); color:var(--blue-dark); }
.privacy-state svg { flex:none; margin-top:2px; }
.privacy-state strong { display:block; font-size:15px; }
.privacy-fields summary { color:var(--reading); font-size:14px; padding-block:6px; }
.privacy-fields details p { margin-top:8px; }
@media(max-width:800px) {
  .privacy-fields { padding:14px; }
  .privacy-fields .account-check, .privacy-fields summary { min-height:44px; }
  .privacy-fields summary { padding-block:10px; }
  .privacy-fields > div p { padding-left:0; }
}
</style>

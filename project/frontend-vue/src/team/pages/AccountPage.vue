<script setup lang="ts">
import SocialLinks from '../SocialLinks.vue'
import { nextTick, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '../auth-store'
import { finishAccountExit } from '../session-api-client'
import { updateNickname, localSecurity, changePassword, withdrawalPreview, requestWithdrawal, withdraw, profile, profilePolicy, saveProfile, errorMessage, phaseName, type Withdrawal, type Profile } from '../policy-api'
const auth = useAuthStore(), router = useRouter()
const nickname = ref(''), currentPassword = ref(''), newPassword = ref(''), passwordAgain = ref(''), canPassword = ref<boolean | null>(null)
const loaded = ref(false), busy = ref(false), error = ref(''), notice = ref(''), preview = ref<Withdrawal | null>(null), dialog = ref<HTMLDialogElement>(), confirmation = ref(''), agreed = ref(false)
const savedProfile = ref<Profile | null>(null), headline = ref(''), bio = ref(''), field = ref('WEB'), isPublic = ref(false), matching = ref(false), available = ref(false)
const policy = ref<{ version: string; publicNotice: string; recommendationNotice: string } | null>(null)
let nicknameAttempt: { body: string; key: string } | null = null, profileAttempt: { body: string; key: string } | null = null
async function act(task: () => Promise<void>) { if (busy.value) return; busy.value = true; error.value = ''; notice.value = ''; try { await task() } catch (e) { error.value = errorMessage(e) } finally { busy.value = false } }
async function load() { await act(async () => { const [security, data, leaving, terms] = await Promise.all([localSecurity(), profile(), withdrawalPreview(), profilePolicy()]); canPassword.value = security.passwordChangeAvailable; savedProfile.value = data; preview.value = leaving; policy.value = terms; nickname.value = auth.member?.nickname ?? ''; headline.value = data?.headline ?? ''; bio.value = data?.bio ?? ''; field.value = data?.field ?? 'WEB'; isPublic.value = data?.isPublic ?? false; matching.value = data?.matchingOptIn ?? false; available.value = data?.availableForNewWork ?? false; loaded.value = true }) }
function saveNickname() { return act(async () => { if (!auth.member) return; const body = JSON.stringify([nickname.value.trim(), auth.member.nickname]); if (nicknameAttempt?.body !== body) nicknameAttempt = { body, key: crypto.randomUUID() }; await updateNickname(nickname.value.trim(), auth.member.nickname, nicknameAttempt.key); await auth.reloadMember(); notice.value = '닉네임을 변경했습니다.' }) }
function saveIntroduction() { return act(async () => { if (!policy.value) return; const input = { headline: headline.value.trim(), bio: bio.value, field: field.value.trim(), skills: (savedProfile.value?.skills ?? []).map(x => ({ skillId: x.skillId })), matchingOptIn: matching.value, isPublic: isPublic.value, availableForNewWork: available.value, expectedRowVersion: savedProfile.value?.rowVersion ?? 0, consentVersion: policy.value.version }; const body = JSON.stringify(input); if (profileAttempt?.body !== body) profileAttempt = { body, key: crypto.randomUUID() }; savedProfile.value = await saveProfile(input, profileAttempt.key); notice.value = '프로필을 저장했습니다.' }) }
function savePassword() { return act(async () => { try { if (newPassword.value !== passwordAgain.value) throw new Error('새 비밀번호를 동일하게 입력해 주세요.'); if (new TextEncoder().encode(newPassword.value).length > 72) throw new Error('새 비밀번호는 UTF-8 기준 72바이트 이하여야 합니다.'); await changePassword(currentPassword.value, newPassword.value); finishAccountExit(); auth.notice = '비밀번호를 변경했습니다. 다시 로그인해 주세요.'; await router.replace('/login') } finally { currentPassword.value = ''; newPassword.value = ''; passwordAgain.value = '' } }) }
async function openWithdrawal() {
  if (busy.value) return
  await act(async () => {
    preview.value = await withdrawalPreview()
    confirmation.value = ''
    agreed.value = false
  })
  if (error.value || !preview.value) return
  await nextTick()
  dialog.value?.showModal()
}
function leave() { return act(async () => { if (!preview.value || !agreed.value) return; if (!preview.value.canWithdraw) { preview.value = await requestWithdrawal(); notice.value = '탈퇴 요청을 접수했습니다. 진행 중인 계약을 먼저 정리해 주세요.'; dialog.value?.close(); return } if (confirmation.value !== '탈퇴') return; await withdraw(); finishAccountExit(); auth.notice = '탈퇴가 완료되어 로그인이 해제되었습니다.'; await router.replace('/login') }) }
onMounted(load)
</script>
<template>
  <div class="page-head"><div><h1>회원정보</h1><p class="muted">로그인 정보와 공개 프로필을 관리하세요.</p></div><button :disabled="busy" @click="load">최신 정보 불러오기</button></div>
  <p v-if="error" role="alert" class="error">{{ error }}</p><p v-if="notice" role="status" class="message">{{ notice }}</p>
  <p v-if="busy" role="status" class="muted">{{ loaded ? '변경 사항을 확인하는 중…' : '회원정보를 불러오는 중…' }}</p>
  <div v-if="loaded" class="account-grid member-settings">
    <div class="settings-column">
      <section class="panel fields" :inert="busy">
        <h2>기본 정보</h2>
        <div>
          <label>로그인 아이디<input :value="auth.member?.loginId" readonly aria-describedby="accountpage-help-1"></label>
          <small id="accountpage-help-1">가입한 아이디와 인증 식별자는 바꿀 수 없어요.</small>
        </div>
        <form class="fields" @submit.prevent="saveNickname">
          <label>닉네임<input v-model="nickname" minlength="2" maxlength="20" autocomplete="nickname" required></label>
          <button class="primary" :disabled="busy">닉네임 저장</button>
        </form>
      </section>
      <SocialLinks v-if="canPassword !== null" :password-required="canPassword" />

      <section class="panel fields" :inert="busy">
        <h2>비밀번호</h2>
        <form v-if="canPassword === true" class="fields" @submit.prevent="savePassword">
          <label>현재 비밀번호<input v-model="currentPassword" type="password" autocomplete="current-password" required></label>
          <label>새 비밀번호<input v-model="newPassword" type="password" autocomplete="new-password" minlength="12" maxlength="72" required aria-describedby="new-password-rule"></label>
          <small id="new-password-rule">12자 이상, UTF-8 기준 72바이트 이하</small>
          <label>새 비밀번호 확인<input v-model="passwordAgain" type="password" autocomplete="new-password" required></label>
          <small>변경하면 로그인한 모든 기기에서 다시 로그인해야 해요.</small>
          <button :disabled="busy">비밀번호 변경</button>
        </form>
        <p v-else-if="canPassword === false" class="muted">소셜 로그인 전용 계정은 로그인한 인증 제공자에서 비밀번호를 관리해 주세요.</p>
        <p v-else class="muted">비밀번호 설정을 확인하는 중…</p>
      </section>
    </div>
    <div class="settings-column" :inert="busy">
      <section class="panel fields">
        <div class="settings-head">
          <h2>개발자 프로필</h2>
          <RouterLink to="/profile" class="text-link">기술과 경험 관리</RouterLink>
        </div>
        <p v-if="savedProfile" class="muted">저장된 상태 · {{ savedProfile.isPublic ? '공개' : '비공개' }} · {{ savedProfile.matchingOptIn ? '추천 동의' : '추천 미동의' }}</p>
        <form class="fields" @submit.prevent="saveIntroduction">
          <label>한 줄 소개<input v-model="headline" maxlength="120" required></label>
          <label>활동 분야<input v-model="field" maxlength="40" required></label>
          <label>소개<textarea v-model="bio" maxlength="4000" rows="5"></textarea></label>
          <p v-if="savedProfile?.skills.length" class="muted">등록한 기술 · {{ savedProfile.skills.map(x => x.name).join(', ') }}</p>
          <div class="privacy-options">
            <p id="visibility-help" class="muted">{{ policy?.publicNotice }}</p>
            <label class="check"><input v-model="isPublic" type="checkbox" aria-describedby="visibility-help">프로필 공개</label>
            <p id="recommendation-help" class="muted">{{ policy?.recommendationNotice }}</p>
            <label class="check"><input v-model="matching" type="checkbox" aria-describedby="recommendation-help">AI 추천에 프로필 사용 동의</label>
            <label class="check"><input v-model="available" type="checkbox">새로운 작업 가능</label>
          </div>
          <button class="primary" :disabled="busy || !policy">프로필 저장</button>
        </form>
      </section>
      <section class="panel fields">
        <h2>서비스 이용 종료</h2>
        <p class="muted">진행 중인 계약을 확인한 뒤 탈퇴를 요청할 수 있어요. 계약과 필요한 거래 기록은 별도로 관리됩니다.</p>
        <div v-if="preview?.activeWorkspaces.length">
          <p><strong>먼저 정리할 계약</strong></p>
          <ul>
            <li v-for="item in preview.activeWorkspaces" :key="item.workspaceId">
              <span>프로젝트 #{{ item.workspaceId }} · </span>
              <RouterLink v-if="item.phase === 'NEGOTIATING'" to="/home" class="text-link">내 작업에서 협의 종료하기</RouterLink>
              <RouterLink v-else :to="'/change?workspace=' + item.workspaceId" class="text-link">{{ phaseName(item.phase) }} · 계약 확인</RouterLink>
            </li>
          </ul>
        </div>
        <p v-if="preview?.request && !preview.request.completedAt" class="message">탈퇴 요청 접수: {{ new Date(preview.request.requestedAt).toLocaleString('ko-KR') }}</p>
        <button class="danger-outline" :disabled="busy || !preview" @click="openWithdrawal">탈퇴 절차 확인</button>
      </section>
    </div>
  </div>
  <dialog ref="dialog" class="modal" aria-labelledby="withdraw-title" @cancel="busy && $event.preventDefault()">
    <div class="page-head">
      <h2 id="withdraw-title">{{ preview?.canWithdraw ? '회원탈퇴 확인' : '진행 중인 계약이 있어요' }}</h2>
      <button autofocus :disabled="busy" aria-label="닫기" @click="dialog?.close()">닫기</button>
    </div>
    <p v-if="error" role="alert" class="error">{{ error }}</p>
    <form class="fields" @submit.prevent="leave">
      <template v-if="preview?.canWithdraw">
        <p>모집과 지원을 정리하고 공개 프로필에서 내 정보를 숨깁니다. 기존 로그인은 종료되며, 계약과 지급 기록은 권한이 있는 참여자가 계속 확인할 수 있어요.</p>
        <label>계속하려면 ‘탈퇴’를 입력해 주세요.<input v-model="confirmation" autocomplete="off" required></label>
      </template>
      <template v-else>
        <p>계약의 종료 또는 정해진 중단 절차를 마친 뒤 탈퇴할 수 있어요. 지금 요청을 접수해도 계약이 자동으로 종료되지는 않습니다.</p>
        <ul><li v-for="item in preview?.activeWorkspaces" :key="item.workspaceId">프로젝트 #{{ item.workspaceId }} · {{ phaseName(item.phase) }}</li></ul>
      </template>
      <label class="check"><input v-model="agreed" type="checkbox" required>처리 내용을 확인했습니다.</label>
      <button class="danger" :disabled="busy || !agreed || preview?.canWithdraw && confirmation !== '탈퇴'">{{ busy ? '처리 중…' : preview?.canWithdraw ? '탈퇴 완료하기' : '탈퇴 요청 접수' }}</button>
    </form>
  </dialog>
</template>

<style scoped>
.settings-column { display: grid; align-content: start; gap: 20px; }
.member-settings .settings-column > .panel { margin: 0; }
.member-settings small { display: block; margin-top: 6px; }
.settings-head { display: flex; align-items: center; flex-wrap: wrap; gap: 8px; justify-content: space-between; }
.privacy-options { display: grid; padding: 16px; gap: 12px; background: var(--soft); border-radius: 10px; }
.privacy-options p + label + p { padding-top: 12px; border-top: 1px solid var(--line); }
</style>

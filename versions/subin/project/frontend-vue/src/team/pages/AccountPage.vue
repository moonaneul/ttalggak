<script setup lang="ts">
import { profilePublicationIssue } from '../access'
import PasswordField from '../PasswordField.vue'
import { X } from 'lucide-vue-next'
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
type Area = 'load' | 'nickname' | 'password' | 'profile' | 'withdrawal'
const area = ref<Area>('load')
const withdrawalTrigger = ref<HTMLButtonElement>()
const retentionNotice = '탈퇴 후에도 계약과 지급 기록, 거래 근거 문서와 확정된 검수 증빙은 보존됩니다. 해당 거래 당사자만 기존 권한 범위에서 확인할 수 있어요. 탈퇴한 계정으로는 열람할 수 없어요.'
const newPasswordField = ref<InstanceType<typeof PasswordField>>()
const repeatPasswordField = ref<InstanceType<typeof PasswordField>>()
async function act(section: Area, task: () => Promise<void>) {
  if (busy.value) return
  area.value = section
  busy.value = true
  error.value = notice.value = ''
  try { await task() }
  catch (e) {
    error.value = e instanceof TypeError ? '서버에 연결할 수 없어요. 연결 상태를 확인한 뒤 다시 시도해 주세요.' : errorMessage(e)
  } finally { busy.value = false }
}
function closeWithdrawal() {
  confirmation.value = ''
  agreed.value = false
  if (area.value === 'withdrawal') error.value = ''
  withdrawalTrigger.value?.focus()
}
async function load() { await act('load', async () => { const [security, data, leaving, terms] = await Promise.all([localSecurity(), profile(), withdrawalPreview(), profilePolicy()]); canPassword.value = security.passwordChangeAvailable; savedProfile.value = data; preview.value = leaving; policy.value = terms; nickname.value = auth.member?.nickname ?? ''; headline.value = data?.headline ?? ''; bio.value = data?.bio ?? ''; field.value = data?.field ?? 'WEB'; isPublic.value = data?.isPublic ?? false; matching.value = data?.matchingOptIn ?? false; available.value = data?.availableForNewWork ?? false; loaded.value = true }) }
function saveNickname() { return act('nickname', async () => { if (!auth.member) return; const body = JSON.stringify([nickname.value.trim(), auth.member.nickname]); if (nicknameAttempt?.body !== body) nicknameAttempt = { body, key: crypto.randomUUID() }; await updateNickname(nickname.value.trim(), auth.member.nickname, nicknameAttempt.key); await auth.reloadMember(); notice.value = '닉네임을 변경했습니다.' }) }
function saveIntroduction() {
  return act('profile', async () => {
    if (!policy.value) return
    const skills = savedProfile.value?.skills ?? []
    const issue = profilePublicationIssue(isPublic.value, skills, savedProfile.value?.experiences)
    if (issue) { error.value = issue; return }
    const input = {
      headline: headline.value.trim(), bio: bio.value, field: field.value.trim(),
      skills: skills.map(x => ({ skillId: x.skillId })),
      matchingOptIn: matching.value, isPublic: isPublic.value, availableForNewWork: available.value,
      expectedRowVersion: savedProfile.value?.rowVersion ?? 0, consentVersion: policy.value.version,
    }
    const body = JSON.stringify(input)
    if (profileAttempt?.body !== body) profileAttempt = { body, key: crypto.randomUUID() }
    savedProfile.value = await saveProfile(input, profileAttempt.key)
    notice.value = '프로필을 저장했습니다.'
  })
}
async function savePassword() {
  if (busy.value) return
  if (newPassword.value !== passwordAgain.value || [...newPassword.value].length < 12
      || new TextEncoder().encode(newPassword.value).length > 72) {
    area.value = 'password'
    notice.value = ''
    const mismatch = newPassword.value !== passwordAgain.value
    error.value = mismatch ? '새 비밀번호를 동일하게 입력해 주세요.'
      : '새 비밀번호는 12자 이상, UTF-8 기준 72바이트 이하여야 합니다.'
    await nextTick()
    const target = mismatch ? repeatPasswordField : newPasswordField
    target.value?.focus()
    return
  }
  await act('password', async () => {
    try {
      await changePassword(currentPassword.value, newPassword.value)
      finishAccountExit()
      auth.notice = '비밀번호를 변경했습니다. 다시 로그인해 주세요.'
      await router.replace('/login')
    } finally {
      currentPassword.value = newPassword.value = passwordAgain.value = ''
    }
  })
}
async function openWithdrawal() {
  if (busy.value) return
  await act('withdrawal', async () => {
    preview.value = await withdrawalPreview()
    confirmation.value = ''
    agreed.value = false
  })
  if (error.value || !preview.value) return
  await nextTick()
  dialog.value?.showModal()
}
function leave() { return act('withdrawal', async () => { if (!preview.value || !agreed.value) return; if (!preview.value.canWithdraw) { preview.value = await requestWithdrawal(); notice.value = '탈퇴 요청을 접수했습니다. 진행 중인 계약을 먼저 정리해 주세요.'; dialog.value?.close(); return } if (confirmation.value !== '탈퇴') return; await withdraw(); finishAccountExit(); auth.notice = '탈퇴가 완료되어 로그인이 해제되었습니다.'; await router.replace('/login') }) }
async function logoutEverywhere() {
  if (busy.value || auth.logoutPending || !window.confirm('현재 기기를 포함한 모든 기기에서 로그아웃할까요?')) return
  await auth.logout('ALL')
  await router.replace('/')
}
onMounted(load)
</script>
<template>
  <div class="page-head"><div><h1>회원정보</h1><p class="muted">로그인 정보와 프로필 공개 범위를 관리하세요. 기술과 작업 경험은 개발자 프로필에서 편집할 수 있어요.</p></div><button :disabled="busy" @click="load">최신 정보 불러오기</button></div>
  <p v-if="area === 'load' && error" role="alert" class="error">{{ error }}</p>
  <p v-if="busy && area === 'load'" role="status" class="muted">{{ loaded ? '변경 사항을 확인하는 중…' : '회원정보를 불러오는 중…' }}</p>
  <div v-if="loaded" class="account-grid member-settings">
    <div class="settings-column">
      <section class="panel fields" :inert="busy">
        <h2>기본 정보</h2>
        <div>
          <label>로그인 아이디<input :value="auth.member?.loginId" readonly aria-describedby="accountpage-help-1"></label>
          <small id="accountpage-help-1">가입할 때 정한 아이디는 바꿀 수 없어요.</small>
        </div>
        <form class="fields" @submit.prevent="saveNickname">
          <label>닉네임<input v-model="nickname" minlength="2" maxlength="20" autocomplete="nickname" required></label>
          <p v-if="area === 'nickname' && error" role="alert" class="error">{{ error }}</p>
          <p v-if="area === 'nickname' && notice" role="status" class="message">{{ notice }}</p>
          <button class="primary" :disabled="busy">{{ busy && area === 'nickname' ? '저장 중…' : '닉네임 저장' }}</button>
        </form>
      </section>
      <SocialLinks v-if="canPassword !== null" :password-required="canPassword" />

      <section class="panel fields" :inert="busy">
        <h2>비밀번호</h2>
        <form v-if="canPassword === true" class="fields" @submit.prevent="savePassword">
          <PasswordField v-model="currentPassword" field-id="current-password" label="현재 비밀번호" autocomplete="current-password" />
          <div>
            <PasswordField ref="newPasswordField" v-model="newPassword" field-id="new-password" label="새 비밀번호"
              autocomplete="new-password" minlength="12" maxlength="72" aria-describedby="new-password-rule" />
            <small id="new-password-rule">12자 이상으로 입력해 주세요. 한글 한 글자는 보통 3바이트이며 전체는 72바이트까지 가능해요.</small>
          </div>
          <PasswordField ref="repeatPasswordField" v-model="passwordAgain" field-id="repeat-password" label="새 비밀번호 확인" autocomplete="new-password" />
          <small>변경하면 로그인한 모든 기기에서 다시 로그인해야 해요.</small>
          <p v-if="area === 'password' && error" role="alert" class="error">{{ error }}</p>
          <button :disabled="busy">{{ busy && area === 'password' ? '변경 중…' : '비밀번호 변경' }}</button>
        </form>
        <p v-else-if="canPassword === false" class="muted">소셜 로그인 전용 계정의 비밀번호는 가입에 사용한 카카오나 네이버에서 변경해 주세요.</p>
        <p v-else class="muted">비밀번호 설정을 확인하는 중…</p>
      </section>
    </div>
    <div class="settings-column" :inert="busy">
      <section class="panel fields">
        <div class="settings-head">
          <h2>개발자 프로필</h2>
          <RouterLink to="/profile" class="text-link">기술과 경험 관리</RouterLink>
        </div>
        <p v-if="savedProfile" class="muted">저장된 상태 · {{ savedProfile.isPublic && savedProfile.matchingOptIn ? '공개' : '나만 보기' }} · {{ savedProfile.matchingOptIn ? '추천 동의' : '추천 미동의' }} · {{ savedProfile.availableForNewWork ? '새 작업 가능' : '새 작업을 받지 않음' }}</p>
        <form class="fields" @submit.prevent="saveIntroduction">
          <label>한 줄 소개<input v-model="headline" maxlength="120" required></label>
          <label>활동 분야<input v-model="field" maxlength="40" required></label>
          <label>소개<textarea v-model="bio" maxlength="4000" rows="5"></textarea></label>
          <p v-if="savedProfile?.skills.length" class="muted">등록한 기술 · {{ savedProfile.skills.map(x => x.name).join(', ') }}</p>
          <div class="privacy-options">
            <p v-if="isPublic !== matching" class="muted">다른 회원에게 프로필을 보여 주려면 프로필 공개와 AI 추천 동의를 모두 선택하고 저장해 주세요.</p>
            <p id="visibility-help" class="muted">{{ policy?.publicNotice }}</p>
            <label class="check"><input v-model="isPublic" type="checkbox" aria-describedby="visibility-help">프로필 공개</label>
            <p id="recommendation-help" class="muted">{{ policy?.recommendationNotice }}</p>
            <label class="check"><input v-model="matching" type="checkbox" aria-describedby="recommendation-help">AI 추천에 프로필 사용 동의</label>
            <label class="check"><input v-model="available" type="checkbox">새로운 작업 가능</label>
          </div>
          <p v-if="area === 'profile' && error" role="alert" class="error">{{ error }}</p>
          <p v-if="area === 'profile' && notice" role="status" class="message">{{ notice }}</p>
          <button class="primary" :disabled="busy || !policy">{{ busy && area === 'profile' ? '저장 중…' : '프로필 저장' }}</button>
        </form>
      </section>
      <section class="panel fields">
        <h2>로그인 관리</h2>
        <p class="muted">모든 기기에서 로그아웃하면 현재 화면을 포함해 다시 로그인해야 해요.</p>
        <button type="button" :disabled="busy || auth.logoutPending" @click="logoutEverywhere">모든 기기에서 로그아웃</button>
      </section>
      <section class="panel fields">
        <h2>서비스 이용 종료</h2>
        <p class="muted">진행 중인 계약을 확인한 뒤 탈퇴를 요청할 수 있어요. {{ retentionNotice }}</p>
        <div v-if="preview?.activeWorkspaces.length">
          <p><strong>먼저 정리할 계약</strong></p>
          <ul>
            <li v-for="item in preview.activeWorkspaces" :key="item.workspaceId">
              <RouterLink v-if="item.phase === 'NEGOTIATING'" :to="{ name: 'my-projects', query: { phase: 'NEGOTIATING' } }" class="text-link">내 프로젝트에서 협의 종료하기</RouterLink>
              <RouterLink v-else :to="'/change?workspace=' + item.workspaceId" class="text-link">{{ phaseName(item.phase) }} · 계약 확인</RouterLink>
            </li>
          </ul>
        </div>
        <p v-if="preview?.request && !preview.request.completedAt" class="message">탈퇴 요청 접수: {{ new Date(preview.request.requestedAt).toLocaleString('ko-KR', { timeZone: 'Asia/Seoul' }) }}</p>
        <p v-if="area === 'withdrawal' && error && !dialog?.open" role="alert" class="error">{{ error }}</p>
        <p v-if="area === 'withdrawal' && notice" role="status" class="message">{{ notice }}</p>
        <button ref="withdrawalTrigger" class="danger-outline" :disabled="busy || !preview" @click="openWithdrawal">탈퇴 절차 확인</button>
      </section>
    </div>
  </div>
  <dialog ref="dialog" class="modal" aria-labelledby="withdraw-title" @close="closeWithdrawal" @cancel="busy && $event.preventDefault()">
    <div class="page-head">
      <h2 id="withdraw-title">{{ preview?.canWithdraw ? '회원탈퇴 확인' : '진행 중인 계약이 있어요' }}</h2>
      <button autofocus :disabled="busy" aria-label="닫기" @click="dialog?.close()"><X :size="18" aria-hidden="true" />닫기</button>
    </div>
    <p v-if="area === 'withdrawal' && error" role="alert" class="error">{{ error }}</p>
    <form class="fields" @submit.prevent="leave">
      <template v-if="preview?.canWithdraw">
        <p>모집과 지원을 정리하고 공개 프로필에서 내 정보를 숨깁니다. 기존 로그인은 종료됩니다.</p>
      </template>
      <template v-else>
        <p>계약의 종료 또는 정해진 중단 절차를 마친 뒤 탈퇴할 수 있어요. 지금 요청을 접수해도 계약이 자동으로 종료되지는 않습니다.</p>
        <ul><li v-for="item in preview?.activeWorkspaces" :key="item.workspaceId">프로젝트 #{{ item.workspaceId }} · {{ phaseName(item.phase) }}</li></ul>
      </template>
      <p>{{ retentionNotice }}</p>
      <label v-if="preview?.canWithdraw">계속하려면 ‘탈퇴’를 입력해 주세요.<input v-model="confirmation" autocomplete="off" required></label>
      <label class="check"><input v-model="agreed" type="checkbox" required>처리 내용을 확인했습니다.</label>
      <button class="danger" :disabled="busy || !agreed || preview?.canWithdraw && confirmation !== '탈퇴'">{{ busy ? '처리 중…' : preview?.canWithdraw ? '탈퇴 완료하기' : '탈퇴 요청 접수' }}</button>
    </form>
  </dialog>
</template>

<style scoped>
.settings-column { display: grid; align-content: start; gap: 20px; }
.member-settings .settings-column > .panel { margin: 0; }
.member-settings small { display: block; margin-top: 6px; }
.member-settings .settings-column :is(.error,.message) { margin: 0; }
.member-settings .settings-column .text-link { display: inline-flex; min-height: 44px; align-items: center; }
.settings-column label.check:not(:last-child) { cursor: pointer; }
.settings-head { display: flex; align-items: center; flex-wrap: wrap; gap: 8px; justify-content: space-between; }
.privacy-options { display: grid; padding: 16px; gap: 12px; background: var(--soft); border-radius: 10px; }
.privacy-options p + label + p { padding-top: 12px; border-top: 1px solid var(--line); }
@media (max-width: 580px) {
  .privacy-options { padding: 12px; gap: 8px; }
  .settings-column .privacy-options label.check { padding-block: 10px; min-height: 44px; }
}
</style>

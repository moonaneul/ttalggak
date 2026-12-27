<script setup lang="ts">
import { displayName, displayText } from "../display-label"
import AccountSessions from '../AccountSessions.vue'
import HelpTip from '../HelpTip.vue'
import { projectLink } from '../dashboard-links'
import SocialLinks from '../SocialLinks.vue'
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '../auth-store'
import { finishAccountExit } from '../session-api-client'
import { updateNickname, localSecurity, changePassword, withdrawalPreview, requestWithdrawal, withdraw, myProject, type DashboardProject, errorMessage, phaseName, type Withdrawal } from '../policy-api'
const auth = useAuthStore(), router = useRouter()
const nickname = ref(''), currentPassword = ref(''), newPassword = ref(''), passwordAgain = ref(''), canPassword = ref<boolean | null>(null)
const visibleNickname = computed({ get: () => displayName(nickname.value), set: (value: string) => { nickname.value = value } })
const loaded = ref(false), busy = ref(false), error = ref(''), notice = ref(''), preview = ref<Withdrawal | null>(null), dialog = ref<HTMLDialogElement>(), confirmation = ref(''), agreed = ref(false)
const logoutDialog = ref<HTMLDialogElement>()
const admin = auth.member?.accountType === 'ADMIN'
const projects = ref<Record<string, DashboardProject>>({})
let nicknameAttempt: { body: string; key: string } | null = null
async function act(task: () => Promise<void>) {
  if (busy.value) return
  busy.value = true
  error.value = notice.value = ''
  try { await task() } catch (e) { error.value = errorMessage(e) }
  finally { busy.value = false }
}

const retentionNotice = '탈퇴 후에도 계약과 지급 기록, 거래 근거 문서와 확정된 검수 증빙은 보존됩니다. 해당 거래 당사자만 기존 권한 범위에서 확인할 수 있어요. 탈퇴한 계정으로는 열람할 수 없어요.'
async function refreshWithdrawal() {
  const state = await withdrawalPreview()
  preview.value = state
  const rows = await Promise.all(state.activeWorkspaces.map(({workspaceId}) =>
    myProject(workspaceId).catch(() => undefined)))
  projects.value = Object.fromEntries(rows.flatMap(row => row ? [[row.workspaceId,row]] : []))
}

function load() {
  return act(async () => {
    const [security] = await Promise.all([localSecurity(), admin ? undefined : refreshWithdrawal()])
    canPassword.value = security.passwordChangeAvailable
    nickname.value = auth.member?.nickname ?? ''
    loaded.value = true
  })
}
function saveNickname() { return act(async () => { if (!auth.member) return; const body = JSON.stringify([nickname.value.trim(), auth.member.nickname]); if (nicknameAttempt?.body !== body) nicknameAttempt = { body, key: crypto.randomUUID() }; await updateNickname(nickname.value.trim(), auth.member.nickname, nicknameAttempt.key); await auth.reloadMember(); notice.value = '닉네임을 바꿨어요.' }) }
function savePassword() { return act(async () => { try { if (newPassword.value !== passwordAgain.value) throw new Error('새 비밀번호가 서로 달라요. 다시 입력해 주세요.'); if (new TextEncoder().encode(newPassword.value).length > 72) throw new Error('비밀번호가 너무 길어요. 조금 줄여 주세요.'); await changePassword(currentPassword.value, newPassword.value); finishAccountExit(); auth.notice = '비밀번호를 바꿨어요. 다시 로그인해 주세요.'; await router.replace('/login') } finally { currentPassword.value = ''; newPassword.value = ''; passwordAgain.value = '' } }) }
function openWithdrawal() { return act(async () => { await refreshWithdrawal(); confirmation.value = ''; agreed.value = false; dialog.value?.showModal() }) }
function leave() { return act(async () => { if (!preview.value || !agreed.value) return; if (!preview.value.canWithdraw) { preview.value = await requestWithdrawal(); notice.value = '탈퇴 요청을 접수했어요. 계약이 끝나면 직접 탈퇴를 마쳐 주세요.'; dialog.value?.close(); return } if (confirmation.value !== '탈퇴') return; await withdraw(); finishAccountExit(); auth.notice = '회원 탈퇴를 마치고 로그아웃했어요.'; await router.replace('/login') }) }
const allDevices = ref(false)
function signOut() {
  logoutDialog.value?.close()
  return auth.logout(allDevices.value ? 'ALL' : 'CURRENT')
}
onMounted(load)
</script>
<template>
  <AccountSessions v-if="loaded" />
  <div class="page-head"><h1>{{ admin ? '관리자 보안 설정' : '회원정보' }}</h1>
    <button v-if="loaded" type="button" :disabled="busy || auth.logoutPending" @click="allDevices = false; logoutDialog?.showModal()">로그아웃</button>
  </div>
  <p v-if="error" role="alert" class="error">{{ error }}</p><p v-if="notice" role="status" class="message">{{ notice }}</p>
  <p v-if="!loaded" role="status">회원정보를 불러오는 중…</p><div v-else class="account-grid settings-grid" :class="{ security: admin }" :inert="busy">
    <section v-if="!admin" class="panel fields member-info">
      <div class="section-heading"><h2>기본 정보</h2><RouterLink to="/profile" class="text-link">프로필 관리 →</RouterLink></div>
      <div class="login-id"><span>아이디</span><strong>{{ auth.member?.loginId }}</strong></div>
      <form class="nickname-line" @submit.prevent="saveNickname">
        <label>닉네임<input v-model="visibleNickname" minlength="2" maxlength="20" required></label>
        <button class="primary" :disabled="busy || nickname === auth.member?.nickname">저장</button>
      </form>
    </section>
    <section class="panel fields"><h2>{{ admin ? '관리자 비밀번호' : '비밀번호' }} <HelpTip v-if="canPassword === true" label="비밀번호 변경">변경 후 모든 기기에서 다시 로그인해야 해요.</HelpTip></h2><p v-if="admin" class="identity">{{ auth.member?.loginId }}</p><form v-if="canPassword === true" class="fields" @submit.prevent="savePassword"><label>현재 비밀번호<input v-model="currentPassword" type="password" autocomplete="current-password" required></label><label>새 비밀번호<input v-model="newPassword" type="password" autocomplete="new-password" minlength="12" maxlength="72" required></label><label>새 비밀번호 확인<input v-model="passwordAgain" type="password" autocomplete="new-password" required></label><button :disabled="busy">비밀번호 변경</button></form><p v-else-if="canPassword === false" class="muted">연결한 소셜 계정에서 비밀번호를 바꾸세요.</p><p v-else class="muted">비밀번호 설정을 확인하는 중…</p></section>
    <SocialLinks v-if="!admin && canPassword !== null" :password-required="canPassword" />
    <section v-if="!admin" class="panel fields">
      <h2>회원 탈퇴</h2>
      <p class="muted">{{ retentionNotice }}</p>
      <div v-if="preview?.activeWorkspaces.length">
        <p class="muted">탈퇴 전 정리할 계약</p>
        <RouterLink v-for="item in preview.activeWorkspaces" :key="item.workspaceId" class="contract-row"
          :to="(projects[item.workspaceId] && projectLink(projects[item.workspaceId])?.to) ?? { name:'my-projects', query:{phase:item.phase} }">
          <strong>{{ displayText(projects[item.workspaceId]?.title || '계약 #' + item.workspaceId) }}</strong>
          <span class="badge" :data-state="item.phase">{{ phaseName(item.phase) }}</span>
        </RouterLink>
      </div>
      <p v-if="preview?.request && !preview.request.completedAt" class="message">탈퇴 요청 접수: {{ new Date(preview.request.requestedAt).toLocaleString('ko-KR') }}</p><button class="danger-outline" :disabled="busy || !preview" @click="openWithdrawal">{{ preview?.canWithdraw ? '회원 탈퇴하기' : '탈퇴 조건 확인' }}</button></section>
  </div>
  <dialog v-if="!admin" ref="dialog" class="modal leave-account" aria-labelledby="withdraw-title" @cancel="busy && $event.preventDefault()"><div class="page-head"><h2 id="withdraw-title">{{ preview?.canWithdraw ? '회원탈퇴 확인' : '진행 중인 계약이 있어요' }}</h2><button :disabled="busy" aria-label="닫기" @click="dialog?.close()">닫기</button></div><p v-if="error" role="alert" class="error">{{ error }}</p><form class="fields" @submit.prevent="leave"><p>{{ retentionNotice }}</p><template v-if="preview?.canWithdraw"><p>공고 모집과 지원을 정리하고 로그인 정보·공개 프로필을 삭제합니다.</p><label>계속하려면 ‘탈퇴’를 입력해 주세요.<input v-model="confirmation" autocomplete="off" required></label></template><template v-else>
      <div v-for="item in preview?.activeWorkspaces" :key="item.workspaceId" class="contract-row">
        <strong>{{ displayText(projects[item.workspaceId]?.title || '계약 #' + item.workspaceId) }}</strong>
        <span class="badge" :data-state="item.phase">{{ phaseName(item.phase) }}</span>
      </div>
      <p class="leave-later">탈퇴를 요청해도 계약이 자동으로 종료되지는 않습니다. 계약이 끝나면 탈퇴를 직접 마쳐 주세요.</p>
    </template><label class="check"><input v-model="agreed" type="checkbox" required>처리 내용을 확인했습니다.</label><button class="danger" :disabled="busy || !agreed || preview?.canWithdraw && confirmation !== '탈퇴'">{{ busy ? '처리 중…' : preview?.canWithdraw ? '탈퇴 완료하기' : '탈퇴 요청 접수' }}</button></form></dialog>
  <dialog ref="logoutDialog" class="modal logout-confirm" aria-labelledby="logout-all-title">
    <h2 id="logout-all-title">로그아웃할까요?</h2>
    <label class="check"><input v-model="allDevices" type="checkbox">다른 기기에서도 로그아웃</label>
    <div class="actions">
      <button type="button" autofocus @click="logoutDialog?.close()">취소</button>
      <button type="button" class="danger" :disabled="auth.logoutPending" @click="signOut">로그아웃</button>
    </div>
  </dialog>
</template>
<style scoped>
.contract-row { display:flex; gap:10px; justify-content:space-between; align-items:center; margin-top:10px; background:var(--soft); border-radius:10px; padding:14px; color:inherit; overflow-wrap:anywhere; text-decoration:none }
.contract-row span { flex:none }
a.contract-row:hover strong { text-decoration:underline }
.team-app .logout-confirm { text-align:center; margin:auto }
.logout-confirm .page-head, .logout-confirm .actions { justify-content:center }
.team-app .logout-confirm .actions { margin-top:22px; justify-content:center }
.team-app .logout-confirm .check { display:flex; align-items:center; justify-content:center; margin:18px auto; color:var(--muted); font-size:14px }
.team-app .settings-grid { align-items:stretch; }
.team-app .settings-grid > section { align-content:start; }
.team-app .settings-grid.security { grid-template-columns:minmax(0,36rem); }
.identity { color:var(--muted); margin:0; }
.team-app .settings-grid button { justify-self:end; }
.team-app .settings-grid .danger-outline { align-self:end; }

.member-info .section-heading { margin:0 0 6px; }
.login-id,.nickname-line { display:flex; align-items:center; gap:12px; }
.login-id { padding:14px 16px; background:var(--soft); border-radius:10px; }
.login-id span,.member-info .text-link { font-size:14px; color:var(--muted); }
.nickname-line { align-items:end; }
.nickname-line label { flex:1; min-width:0; display:grid; gap:7px; }
.nickname-line button { flex:none; }
.team-app dialog.leave-account { padding:clamp(20px,4vw,32px); line-height:1.65; }
.leave-account .page-head { margin:0 0 22px; }
.leave-account .page-head h2 { font-size:21px; }
.leave-account .fields { gap:16px; }
.leave-account .contract-row { margin:0; font-size:16px; }
.leave-account .leave-later { font-size:14px; color:#914214; margin:0; }
.leave-account .check { border-top:1px solid var(--border); padding-top:18px; }
</style>

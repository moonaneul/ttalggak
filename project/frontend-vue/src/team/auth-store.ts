import { defineStore } from 'pinia'
import { ref } from 'vue'
import { errorMessage } from './policy-api'
import * as session from './session-api-client'
export const useAuthStore = defineStore('team-auth', () => {
  const member = ref<session.Member | null>(null)
  const notice = ref('')
  const logoutPending = ref(false)
  let boot: Promise<void> | null = null
  session.onSessionCleared(() => { member.value = null })
  async function bootstrap() { return boot ??= session.restoreSession().then(value => { member.value = value }).catch(error => { notice.value = error instanceof Error ? error.message : '로그인 상태를 확인하지 못했어요.' }) }
  async function resumeSocialLogin() {
    session.beginSocialLogin()
    member.value = await session.restoreSession()
    if (!member.value) throw new Error('로그인 정보를 확인하지 못했어요.')
    notice.value = ''
  }
  async function login(id: string, password: string) { member.value = await session.signIn(id, password); notice.value = '' }
  async function logout(scope: session.LogoutScope) {
    if (logoutPending.value) return
    logoutPending.value = true
    try {
      await session.signOut(scope)
      notice.value = scope === 'ALL' ? '모든 기기에서 로그아웃했어요.' : '로그아웃했어요.'
    } catch (error) {
      notice.value = '서버의 로그아웃을 확인하지 못했습니다. ' + errorMessage(error)
    } finally {
      logoutPending.value = false
    }
  }
  async function reloadMember() { member.value = await session.request<session.Member>('/members/me') }
  return { member, notice, logoutPending, bootstrap, resumeSocialLogin, login, logout, reloadMember }
})

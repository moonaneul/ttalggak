import { defineStore } from 'pinia'
import { computed, ref, watch } from 'vue'
import type { Project } from './change-api'
import * as session from './session-api-client'
export const useAuthStore = defineStore('team-auth', () => {
  const member = ref<session.Member | null>(null)
  const notice = ref('')
  const logoutPending = ref(false)
  const project = ref<Pick<Project, 'workspaceId' | 'mySide'> | null>(null)
  const activeWorkspace = computed(() => project.value?.workspaceId ?? '')
  const projectRole = computed(() => project.value?.mySide ?? null)
  watch(() => member.value?.memberId, () => { project.value = null }, { flush: 'sync' })
  function selectProject(value: Project | undefined) {
    project.value = value ? { workspaceId: value.workspaceId, mySide: value.mySide } : null
  }
  let boot: Promise<void> | null = null
  const sessionExpired = ref(false)
  session.onSessionCleared(explicit => {
    sessionExpired.value = !explicit && member.value !== null
    member.value = null
  })
  async function bootstrap() { return boot ??= session.restoreSession().then(value => { member.value = value }).catch(() => { notice.value = '로그인 상태를 확인하지 못했습니다. 연결을 확인한 뒤 다시 시도해 주세요.' }) }
  async function resumeSocialLogin() {
    session.beginSocialLogin()
    member.value = await session.restoreSession()
    if (!member.value) throw new Error('회원 세션을 확인하지 못했습니다.')
    notice.value = ''
  }
  async function login(id: string, password: string) { member.value = await session.signIn(id, password); notice.value = '' }
  async function logout(scope: session.LogoutScope) {
    if (logoutPending.value) return
    logoutPending.value = true
    try {
      await session.signOut(scope)
      notice.value = '로그아웃했습니다.'
    } catch {
      notice.value = '서버에서 로그아웃 처리를 확인하지 못했어요. 다시 로그인해 확인해 주세요.'
    } finally {
      logoutPending.value = false
    }
  }
  async function reloadMember() { member.value = await session.request<session.Member>('/members/me') }
  return { member, notice, logoutPending, sessionExpired, bootstrap, resumeSocialLogin, login, logout, reloadMember, activeWorkspace, projectRole, selectProject }
})

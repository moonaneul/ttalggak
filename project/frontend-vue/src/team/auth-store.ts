import { defineStore } from 'pinia'
import { computed, ref, watch } from 'vue'
import type { Project } from './change-api'
import * as session from './session-api-client'
export const useAuthStore = defineStore('team-auth', () => {
  const member = ref<session.Member | null>(null)
  const notice = ref('')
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
  async function bootstrap() { return boot ??= session.restoreSession().then(value => { member.value = value }).catch(error => { notice.value = error instanceof Error ? error.message : '로그인 상태를 확인하지 못했습니다.' }) }
  async function resumeSocialLogin() {
    session.beginSocialLogin()
    member.value = await session.restoreSession()
    if (!member.value) throw new Error('회원 세션을 확인하지 못했습니다.')
    notice.value = ''
  }
  async function login(id: string, password: string) { member.value = await session.signIn(id, password); notice.value = '' }
  async function logout(scope: session.LogoutScope) { await session.signOut(scope); notice.value = '로그아웃했습니다.' }
  async function reloadMember() { member.value = await session.request<session.Member>('/members/me') }
  return { member, notice, sessionExpired, bootstrap, resumeSocialLogin, login, logout, reloadMember, activeWorkspace, projectRole, selectProject }
})

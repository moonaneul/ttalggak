<script setup lang="ts">
import { ref } from 'vue'
import { useAuthStore } from './auth-store'

const auth = useAuthStore()
const confirmation = ref<HTMLDialogElement>()

function logoutAll() {
  confirmation.value?.close()
  return auth.logout('ALL')
}
</script>

<template>
  <section class="panel fields" aria-labelledby="account-sessions-title">
    <h2 id="account-sessions-title">로그인 관리</h2>
    <div>
      <button type="button" :disabled="auth.logoutPending" @click="confirmation?.showModal()">모든 기기에서 로그아웃</button>
    </div>
  </section>
  <dialog ref="confirmation" class="modal" aria-labelledby="logout-all-title">
    <div class="page-head"><h2 id="logout-all-title">모든 기기에서 로그아웃할까요?</h2></div>
    <p>이 기기를 포함해 모든 기기에서 다시 로그인해야 해요.</p>
    <div class="actions">
      <button type="button" autofocus @click="confirmation?.close()">취소</button>
      <button type="button" class="danger" :disabled="auth.logoutPending" @click="logoutAll">모든 기기에서 로그아웃</button>
    </div>
  </dialog>
</template>

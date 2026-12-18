<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { errorMessage, postingState } from '../policy-api'
import { changeRestriction, restrictionTarget, type RestrictionKind, type RestrictionTarget } from '../restriction-api'

const route = useRoute()
const identifiers = /^[1-9][0-9]{0,18}$/
const kind = ref<RestrictionKind>(route.query.kind === 'POSTING' ? 'POSTING' : 'MEMBER')
const id = ref(typeof route.query.id === 'string' && identifiers.test(route.query.id) ? route.query.id : '')
const reportId = computed(() => typeof route.query.reportId === 'string' && identifiers.test(route.query.reportId)
  && route.query.kind === kind.value && route.query.id === id.value ? route.query.reportId : undefined)
const target = ref<RestrictionTarget>()
const reason = ref('')
const busy = ref(false)
const error = ref('')
const notice = ref('')
const release = computed(() => target.value?.status === 'RESTRICTED')
let attempt: { body: string; key: string } | undefined

watch([kind, id], () => {
  target.value = undefined
  notice.value = ''
  error.value = ''
  reason.value = ''
  attempt = undefined
})

async function lookup() {
  if (busy.value || !identifiers.test(id.value.trim())) return
  busy.value = true
  error.value = ''
  notice.value = ''
  target.value = undefined
  reason.value = ''
  try { target.value = await restrictionTarget(kind.value, id.value.trim()) }
  catch (cause) { error.value = errorMessage(cause) }
  finally { busy.value = false }
}

async function apply() {
  const selected = target.value
  const detail = reason.value.trim()
  if (busy.value || !selected || !detail) return
  const body = JSON.stringify([selected.targetKind, selected.targetId, selected.status, detail, reportId.value])
  if (attempt?.body !== body) attempt = { body, key: crypto.randomUUID() }
  busy.value = true
  error.value = ''
  notice.value = ''
  try {
    const result = await changeRestriction(selected, detail, attempt.key, reportId.value)
    target.value = result.target
    const count = result.pausedOrExpiredPostingCount
    if (result.target.status === 'ACTIVE') {
      const requiresReopen = result.target.targetKind === 'MEMBER'
        || ['PAUSED', 'EXPIRED'].includes(result.target.postingStatus ?? '')
      notice.value = requiresReopen
        ? '제한을 해제했어요. 공고 작성자가 새 마감일을 지정하면 다시 모집할 수 있어요.'
        : '제한을 해제했어요.'
    } else {
      notice.value = count > 0
        ? '신규 거래를 제한했고 공개 모집 ' + count + '건을 중지 또는 마감 처리했어요.'
        : '신규 거래를 제한했어요.'
    }
    reason.value = ''
    attempt = undefined
  } catch (cause) {
    error.value = errorMessage(cause)
  } finally {
    busy.value = false
  }
}

onMounted(() => { if (id.value) void lookup() })
</script>

<template>
  <header class="page-head"><h1>계정·공고 제한 관리</h1></header>
  <p v-if="reportId" class="muted">신고 #{{ reportId }}에 연결된 조치 · <RouterLink :to="{ name: 'admin-reports' }">신고 목록</RouterLink></p>
  <form class="panel fields restriction-form" @submit.prevent="lookup">
    <div class="restriction-fields">
      <label>대상 종류<select v-model="kind" :disabled="busy"><option value="MEMBER">계정</option><option value="POSTING">공고</option></select></label>
      <label>{{ kind === 'MEMBER' ? '회원 번호' : '공고 번호' }}
        <input v-model="id" inputmode="numeric" maxlength="19" required :disabled="busy" />
      </label>
    </div>
    <small v-if="id && !identifiers.test(id.trim())" role="alert">번호는 0으로 시작하지 않는 숫자로 최대 19자리까지 입력해 주세요.</small>
    <button type="submit" :disabled="busy || !identifiers.test(id.trim())">대상 확인</button>
  </form>
  <p v-if="notice" role="status">{{ notice }}</p>
  <p v-if="error" class="error" role="alert">{{ error }}</p>
  <section v-if="target" class="panel fields restriction-form">
    <h2>{{ target.label }} <small>#{{ target.targetId }}</small></h2>
    <p>운영 상태 <strong>{{ release ? '제한 중' : '제한 없음' }}</strong></p>
    <p v-if="target.postingStatus">모집 상태 {{ postingState(target.postingStatus) }}</p>
    <form class="fields" @submit.prevent="apply">
      <label>{{ release ? '해제 사유' : '제한 사유' }}
        <textarea v-model="reason" rows="3" maxlength="500" required :disabled="busy" />
      </label>
      <button type="submit" :disabled="busy || !reason.trim()">{{ release ? '제한 해제' : '제한 적용' }}</button>
    </form>
  </section>
</template>

<style scoped>
.restriction-form { max-width: 38rem; margin-bottom: 16px; }
.restriction-fields { display: grid; grid-template-columns: repeat(auto-fit, minmax(12rem, 1fr)); gap: 12px; }
h2, p { margin: 0; }
button { justify-self: start; }
</style>

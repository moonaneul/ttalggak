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
        ? '제한을 해제했어요. 모집을 다시 열려면 공고에서 새 마감일을 지정해 주세요.'
        : '제한을 해제했어요.'
    } else {
      notice.value = count > 0
        ? '새 거래를 제한하고 모집 중인 공고 ' + count + '건을 일시 중지하거나 마감했어요.'
        : '새 거래를 제한했어요.'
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
    <button type="submit" :disabled="busy || !identifiers.test(id.trim())">대상 확인</button>
  </form>
  <p v-if="notice" role="status">{{ notice }}</p>
  <p v-if="error" class="error" role="alert">{{ error }}</p>
  <section v-if="target" class="panel fields restriction-form">
    <h2>{{ target.label }} <small>#{{ target.targetId }}</small></h2>
    <div class="status-line">
      <span class="badge" :data-state="release ? 'CANCELED' : 'COMPLETE'">{{ release ? '이용 제한 중' : '제한 없음' }}</span>
      <span v-if="target.postingStatus" class="badge" :data-state="target.postingStatus">{{ postingState(target.postingStatus) }}</span>
    </div>
    <form class="fields" @submit.prevent="apply">
      <label>{{ release ? '해제 사유' : '제한 사유' }}
        <textarea v-model="reason" rows="3" maxlength="500" required :disabled="busy" />
      </label>
      <button type="submit" :class="release ? 'primary' : 'danger'" :disabled="busy || !reason.trim()">{{ release ? '제한 해제' : '제한 적용' }}</button>
    </form>
  </section>
</template>

<style scoped>
.restriction-form { width:100%; max-width: 960px; margin-bottom: 16px; }
.restriction-fields { display: grid; grid-template-columns: repeat(auto-fit, minmax(12rem, 1fr)); gap: 12px; }
h2, p { margin: 0; }
button { justify-self:end; }
.team-app .restriction-form { gap:22px; }
.restriction-form textarea { min-height:150px; }
.restriction-form .fields { gap:18px; }
.status-line { display:flex; gap:10px; border-bottom:1px solid var(--border); padding-bottom:18px; }
.restriction-form h2 small { color:var(--muted); font-size:14px; }
</style>

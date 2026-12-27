<script setup lang="ts">
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import { onBeforeRouteLeave, onBeforeRouteUpdate } from 'vue-router'
import ResponseHours from './recommendations/ResponseHours.vue'
import { Send } from 'lucide-vue-next'
import { isOpenForRecruitment } from './access'
import { ApiError } from './session-api-client'
import { ownPostings, type Page, type Summary } from './policy-api'
import { sendSupportRequest, type SupportRequest } from './recommendations/matching-api'

const props = defineProps<{
  memberId: string
  directoryQuery?: string
  initialPosting?: string
  initiallyOpen?: boolean
}>()
const expanded = ref(false)
const loading = ref(false)
const sending = ref(false)
const loadError = ref(false)
const error = ref('')
const postings = ref<Summary[]>([])
const postingId = ref('')
const choosePosting = ref<HTMLSelectElement>()
const sent = ref<SupportRequest>()
const greeting = '안녕하세요. 이 공고에 관심이 있으시면 내용을 살펴보고 지원해 주세요.'
const message = ref(greeting)
const responseHours = ref<number | ''>(48)
const messageField = ref<HTMLTextAreaElement>()
const dirty = computed(() => !sent.value && (responseHours.value !== 48 || (!!message.value.trim() && message.value.trim() !== greeting)))
function confirmLeave() {
  if (!dirty.value || window.confirm('작성 중인 지원 요청이 사라져요. 이 화면을 떠날까요?')) return true
  nextTick(() => messageField.value?.focus())
  return false
}
function beforeUnload(event: BeforeUnloadEvent) {
  event.preventDefault()
  event.returnValue = true
}
watch(dirty, (changed, _, cleanup) => {
  if (!changed) return
  window.addEventListener('beforeunload', beforeUnload)
  cleanup(() => window.removeEventListener('beforeunload', beforeUnload))
})
onBeforeRouteLeave(confirmLeave)
onBeforeRouteUpdate(confirmLeave)
const current = computed(() => postings.value.find(posting => posting.postingId === postingId.value))
const existingRoute = ref<'posting-applicants' | 'support-requests'>()
let attempt: { signature: string; key: string } | undefined

async function load() {
  expanded.value = loading.value = true
  loadError.value = false
  existingRoute.value = undefined
  error.value = ''
  const preferred = postingId.value || props.initialPosting
  try {
    const rows: Summary[] = []
    let cursor: string | null = null
    do {
      const page: Page<Summary> = await ownPostings(cursor ?? undefined)
      rows.push(...page.items.filter(isOpenForRecruitment))
      cursor = page.nextCursor
    } while (cursor)
    postings.value = rows
    postingId.value = preferred && rows.some(row => row.postingId === preferred) ? preferred
      : !preferred && rows.length === 1 ? rows[0].postingId : ''
  } catch {
    loadError.value = true
  } finally {
    loading.value = false
    await nextTick()
    choosePosting.value?.focus()
  }
}

function changePosting() {
  error.value = ''
  existingRoute.value = undefined
}

async function send() {
  const posting = current.value
  const text = message.value.trim()
  if (sending.value || !posting || !isOpenForRecruitment(posting) || !text) return
  const hours = responseHours.value
  if (typeof hours !== 'number' || !Number.isInteger(hours) || hours < 1 || hours > 8760) return
  const input = { postingRevisionId: posting.postingRevisionId, recipientId: props.memberId, message: text, responseHours: hours }
  const signature = JSON.stringify([posting.postingId, input])
  if (attempt?.signature !== signature) attempt = { signature, key: crypto.randomUUID() }
  sending.value = true
  changePosting()
  try {
    sent.value = await sendSupportRequest(posting.postingId, input, attempt.key)
  } catch (cause) {
    const code = cause instanceof ApiError ? cause.code : ''
    error.value = ({
      DEVELOPER_UNAVAILABLE: '현재 이 개발자는 새 지원 요청을 받을 수 없어요.',
      INVITATION_ALREADY_PENDING: '이 공고로 보낸 요청이 응답을 기다리고 있어요.',
      APPLICATION_EXISTS: '이 개발자가 이미 이 공고에 지원했어요.',
      STALE_REVISION: '공고 정보가 바뀌었어요. 공고 목록을 다시 불러와 확인해 주세요.',
      POSTING_NOT_OPEN: '모집 중인 공고를 다시 골라 주세요.',
    } as Record<string, string>)[code] ?? '지원 요청을 보내지 못했어요. 다시 시도해 주세요.'
    if (code === 'INVITATION_ALREADY_PENDING') existingRoute.value = 'support-requests'
    if (code === 'APPLICATION_EXISTS') existingRoute.value = 'posting-applicants'
  } finally {
    sending.value = false
  }
}

onMounted(() => { if (props.initiallyOpen) void load() })
</script>

<template>
  <div class="portfolio-request">
    <button v-if="!expanded" type="button" class="primary" aria-expanded="false" @click="load">
      <Send :size="16" aria-hidden="true" /> 이 개발자에게 지원 요청
    </button>
    <section v-else class="fields" aria-labelledby="portfolio-request-title">
      <h2 id="portfolio-request-title">이 개발자에게 지원 요청</h2>
      <p v-if="loading" role="status" class="muted">내 모집 공고를 불러오는 중…</p>
      <div v-else-if="sent" class="fields">
        <p class="message" role="status">지원 요청을 보냈어요. 개발자가 받는 알림에서 공고를 열 수 있어요.</p>
        <RouterLink :to="{ name: 'support-requests', query: { box: 'sent', request: sent.invitationId, posting: sent.postingId } }"
          class="button-link">보낸 요청 확인</RouterLink>
      </div>
      <div v-else-if="loadError" class="fields">
        <p role="alert" class="error">내 공고를 불러오지 못했어요.</p>
        <button type="button" @click="load">다시 불러오기</button>
      </div>
      <div v-else-if="!postings.length" class="fields">
        <p>모집 중인 내 공고가 없어요. 공고를 등록하면 이 개발자에게 요청을 보낼 수 있어요.</p>
        <RouterLink :to="{ name: 'intake', query: { draft: 'new', requestDeveloper: memberId, q: directoryQuery } }"
          class="button-link primary">공고 작성하고 돌아오기</RouterLink>
      </div>
      <form v-else class="fields" @submit.prevent="send">
        <label>보낼 공고
          <select ref="choosePosting" v-model="postingId" required :disabled="sending" @change="changePosting">
            <option value="">공고 선택</option>
            <option v-for="posting in postings" :key="posting.postingId" :value="posting.postingId">{{ posting.title }}</option>
          </select>
        </label>
        <label>개발자에게 전할 메시지<textarea ref="messageField" v-model="message" rows="3" required maxlength="4000" :disabled="sending" /></label>
        <ResponseHours v-model="responseHours" :disabled="sending" :deadline="current?.recruitDeadline" />
        <p v-if="error" role="alert" class="error">{{ error }}</p>
        <RouterLink v-if="existingRoute === 'support-requests'"
          :to="{ name: 'support-requests', query: { box: 'sent', posting: postingId } }" class="text-link">이 공고에 보낸 지원 요청 보기</RouterLink>
        <RouterLink v-if="existingRoute === 'posting-applicants'"
          :to="{ name: 'posting-applicants', params: { id: postingId } }" class="text-link">이 공고의 지원자 보기</RouterLink>
        <div class="actions">
          <button type="submit" class="primary" :disabled="sending || !current || !message.trim() || !!existingRoute">
            {{ sending ? '보내는 중…' : '지원 요청 보내기' }}
          </button>
          <button type="button" :disabled="sending" @click="load">공고 목록 다시 불러오기</button>
        </div>
      </form>
    </section>
  </div>
</template>

<style scoped>
.portfolio-request { border-top: 1px solid var(--border); padding-top: 14px; }
.portfolio-request .button-link { justify-self: start; }
</style>

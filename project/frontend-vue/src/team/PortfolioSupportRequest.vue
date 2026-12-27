<script setup lang="ts">
import { displayText } from "./display-label"
import HelpTip from './HelpTip.vue'
import ResponseHoursField from './ResponseHoursField.vue'
import { computed, nextTick, onMounted, ref } from 'vue'
import { Send } from 'lucide-vue-next'
import { isOpenForRecruitment } from './access'
import { ApiError } from './session-api-client'
import { ownPostings, type Page, type Summary } from './policy-api'
import { defaultResponseHours, sendSupportRequest, validResponseHours, type SupportRequest } from './recommendations/matching-api'

const props = defineProps<{
  memberId: string
  directoryQuery?: string
  initialPosting?: string
  initiallyOpen?: boolean
  recommendationPosting?: string
  recommendationRun?: string
}>()
const expanded = defineModel<boolean>('expanded', { default:false })
const loading = ref(false)
const sending = ref(false)
const loadError = ref(false)
const error = ref('')
const postings = ref<Summary[]>([])
const postingId = ref('')
const choosePosting = ref<HTMLSelectElement>()
const sent = ref<SupportRequest>()
const message = ref('안녕하세요. 이 공고에 관심이 있으시면 내용을 살펴보고 지원해 주세요.')
const responseHours = ref<number | null>(defaultResponseHours)
const current = computed(() => postings.value.find(posting => posting.postingId === postingId.value))
const existingRoute = ref<'posting-applicants' | 'support-requests' | 'posting-recommendations'>()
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
      : rows.length === 1 ? rows[0].postingId : ''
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
  if (sending.value || !posting || !isOpenForRecruitment(posting) || !text || !validResponseHours(responseHours.value)) return
  const aiRunId = posting.postingId === props.recommendationPosting ? props.recommendationRun : undefined
  const input = { postingRevisionId: posting.postingRevisionId, recipientId: props.memberId, message: text, responseHours: responseHours.value, ...(aiRunId ? { aiRunId } : {}) }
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
      INVITATION_ALREADY_PENDING: '이미 이 공고로 지원을 요청했어요. 개발자의 답을 기다려 주세요.',
      APPLICATION_EXISTS: '이 개발자가 이미 이 공고에 지원했어요.',
      STALE_REVISION: '공고 정보가 바뀌었어요. 공고 목록을 다시 불러와 확인해 주세요.',
      POSTING_NOT_OPEN: '모집 중인 공고를 다시 골라 주세요.',
    } as Record<string, string>)[code] ?? '지원 요청을 보내지 못했어요. 다시 시도해 주세요.'
    if (code === 'INVITATION_ALREADY_PENDING') existingRoute.value = 'support-requests'
    if (code === 'APPLICATION_EXISTS') existingRoute.value = 'posting-applicants'
    if (aiRunId && ['STALE_REVISION', 'AI_NOT_READY', 'RESOURCE_NOT_FOUND', 'VALIDATION_FAILED'].includes(code)) {
      error.value = '추천 결과를 다시 확인한 뒤 지원 요청을 보내 주세요.'
      existingRoute.value = 'posting-recommendations'
    }
  } finally {
    sending.value = false
  }
}

onMounted(() => { if (props.initiallyOpen) void load() })
</script>

<template>
  <div class="portfolio-request">
    <div v-if="!expanded" class="request-actions">
      <button type="button" class="primary" aria-expanded="false" @click="load">
      <Send :size="16" aria-hidden="true" /> 이 개발자에게 지원 요청
      </button>
      <slot />
    </div>
    <section v-else class="fields" aria-labelledby="portfolio-request-title">
      <div class="workflow-bar"><h2 id="portfolio-request-title"><HelpTip label="지원 요청"><template #anchor>지원 요청</template>모집 중인 공고를 고르면 개발자에게 알림을 보내요.</HelpTip></h2>
        <button type="button" :disabled="sending || loading" @click="expanded = false">프로필로 돌아가기</button>
      </div>
      <p v-if="loading" role="status" class="muted">내 모집 공고를 불러오는 중…</p>
      <div v-else-if="sent" class="fields">
        <p class="message" role="status">지원 요청을 보냈어요.</p>
        <p class="muted">응답 기한 {{ new Date(sent.expiresAt).toLocaleString('ko-KR', { timeZone: 'Asia/Seoul' }) }}</p>
        <RouterLink :to="{ name: 'support-requests', query: { box: 'sent', request: sent.invitationId, posting: sent.postingId } }"
          class="button-link">보낸 요청 확인</RouterLink>
      </div>
      <div v-else-if="loadError" class="fields">
        <p role="alert" class="error">내 공고를 불러오지 못했어요.</p>
        <button type="button" @click="load">다시 불러오기</button>
      </div>
      <div v-else-if="!postings.length" class="fields">
        <p>모집 중인 공고가 없어요.</p>
        <RouterLink :to="{ name: 'intake', query: { draft: 'new', requestDeveloper: memberId, q: directoryQuery } }"
          class="button-link primary">공고 작성하기</RouterLink>
      </div>
      <form v-else class="fields" @submit.prevent="send">
        <label>보낼 공고
          <select ref="choosePosting" v-model="postingId" required :disabled="sending" @change="changePosting">
            <option value="">공고 선택</option>
            <option v-for="posting in postings" :key="posting.postingId" :value="posting.postingId">{{ displayText(posting.title) }}</option>
          </select>
        </label>
        <label>개발자에게 전할 메시지<textarea v-model="message" rows="3" required maxlength="4000" :disabled="sending" /></label>
        <ResponseHoursField v-model="responseHours" :disabled="sending" />
        <p v-if="error" role="alert" class="error">{{ error }}</p>
        <RouterLink v-if="existingRoute === 'support-requests'"
          :to="{ name: 'support-requests', query: { box: 'sent', posting: postingId } }" class="text-link">이 공고에 보낸 지원 요청 보기</RouterLink>
        <RouterLink v-if="existingRoute === 'posting-applicants'"
          :to="{ name: 'posting-applicants', params: { id: postingId } }" class="text-link">이 공고의 지원자 보기</RouterLink>
        <RouterLink v-if="existingRoute === 'posting-recommendations'"
          :to="{ name: 'posting-recommendations', params: { id: postingId } }" class="text-link">추천 후보 다시 확인</RouterLink>
        <div class="actions">
          <button type="submit" class="primary" :disabled="sending || !current || !message.trim() || !validResponseHours(responseHours) || !!existingRoute">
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
.request-actions { display:flex; flex-wrap:wrap; gap:10px; align-items:center; justify-content:space-between; }
</style>

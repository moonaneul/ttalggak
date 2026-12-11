<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import PublicFeedback from './PublicFeedback.vue'
import { useRoute } from 'vue-router'
import { api, ApiError, post } from './change-api'
import { allPages, basis, getApplication, latestOffer, threads } from './recruitment'
import type { Answer, Application, Offer, Posting, Thread } from './recruitment'

type Listing = Pick<Posting, 'postingId' | 'title' | 'status' | 'recruitDeadline'>
type Summary = Pick<Application, 'applicationId' | 'postingId' | 'applicantId' | 'quoteAmountWon' | 'durationDays' | 'status'>
const board = ref<Listing[]>([])
const mine = ref<Listing[]>([])
const sent = ref<Summary[]>([])
const received = ref<Summary[]>([])
const postingTitles = ref<Record<string,string>>({})
const initialTab = useRoute().query.tab
const tab = ref(initialTab === 'mine' ? '내 공고' : initialTab === 'applied' ? '내 지원' : '모집 공고')
const current = ref<Posting>()
const application = ref<Application>()
const offer = ref<Offer | null>()
const questions = ref<Thread[]>([])
const busy = ref(false)
const message = ref('')
const error = ref('')
const search = ref('')
const owner = computed(() => mine.value.some(row => row.postingId === current.value?.postingId))
const submitted = computed(() => sent.value.find(row => row.postingId === current.value?.postingId))
const listings = computed(() => (tab.value === '내 공고' ? mine.value : board.value)
  .filter(row => row.title.includes(search.value.trim())))
const unresolved = computed(() => {
  const app = application.value
  if (!app) return []
  return current.value?.items.filter(item => {
    const answer = app.answers.find(row => row.itemId === item.itemId)
    if (item.state === 'EXCLUDED' || answer?.state === 'EXCLUDED') return false
    if (item.state === 'KNOWN' && answer?.state === 'INCLUDED') return false
    return !questions.value.some(t => t.itemId === item.itemId && t.basisCurrent && t.status === 'ANSWERED' && t.latestReply)
  }) ?? []
})
const expires = ref('')
const question = ref('')
const itemId = ref('')
const reply = ref({ threadId: '', answer: '', proposedTerm: '', additionalAmountWon: 0, additionalDays: 0 })
const answers = ref<Answer[]>([])
const blank = () => ({ quoteAmountWon: null as number | null, durationDays: null as number | null,
  availableStartDate: '', workPlan: '', additionalCosts: '' })
const form = ref(blank())
const labels: Record<string, string> = {
  OPEN: '모집 중', MATCHED: '선정 완료', EXPIRED: '기한 만료', CANCELED: '취소', CLOSED: '마감',
  SUBMITTED: '지원 완료', ACCEPTED: '수락', SELECTED: '선정', DECLINED: '거절', PENDING: '응답 대기',
  INCLUDED: '포함', EXCLUDED: '제외', DISCUSS: '협의', UNANSWERED: '미답변', KNOWN: '정해짐', UNDECIDED: '미정',
}
const time = (value: string) => new Date(value).toLocaleString('ko-KR')
const money = (value: number) => value.toLocaleString('ko-KR') + '원'
const title = (id: string) => current.value?.items.find(i => i.itemId === id)?.title ?? '#' + id
const summary = (a: Summary) => '개발자 #' + a.applicantId + ' / ' + money(a.quoteAmountWon) + ' / ' + a.durationDays + '일'
let pending: { signature: string; key: string } | undefined
async function send<T>(path: string, body: object) {
  const signature = JSON.stringify([path, body])
  if (pending?.signature !== signature) pending = { signature, key: crypto.randomUUID() }
  const result = await post<T>(path, body, pending.key)
  pending = undefined
  return result
}
async function run(work: () => Promise<void>) {
  if (busy.value) return
  busy.value = true
  message.value = error.value = ''
  try { await work() }
  catch (cause) {
    const code = cause instanceof ApiError ? cause.code : ''
    error.value = ({
      PROFILE_REQUIRED: '먼저 개발자 프로필을 저장해 주세요.',
      APPLICATION_EXISTS: '이미 지원했어요. 내 지원에서 확인해 주세요.',
      STATE_CONFLICT: '공고 상태나 진행 중인 선정 요청을 확인해 주세요.',
      STALE_REVISION: '내용이 변경됐어요. 목록을 새로고침하고 다시 확인해 주세요.',
      VALIDATION_FAILED: '금액, 기간과 필수 입력 내용을 확인해 주세요.',
    } as Record<string,string>)[code] ?? '처리 결과를 확인하지 못했어요. 목록을 새로고침해 주세요.'
  } finally { busy.value = false }
}
async function reload() {
  const [list, own, applications] = await Promise.all([allPages<Listing>('/postings'),
    allPages<Listing>('/members/me/postings'), allPages<Summary>('/members/me/applications')])
  const titles = Object.fromEntries(list.map(row => [row.postingId, row.title]))
  if (tab.value === '내 지원') {
    const missing = applications.filter(a => !titles[a.postingId])
    await Promise.all(missing.map(async a => {
      try {
        titles[a.postingId] = (await api<Posting>('/postings/' + a.postingId)).title
      } catch (cause) {
        if (!(cause instanceof ApiError && cause.code === 'RESOURCE_NOT_FOUND')) throw cause
      }
    }))
  }
  postingTitles.value = titles
  board.value = list
  mine.value = own
  sent.value = applications
  current.value = application.value = undefined
}
async function inspect(id: string) {
  const [app, latest, list] = await Promise.all([getApplication(id), latestOffer(id), threads(id)])
  application.value = app
  offer.value = latest
  questions.value = list
  expires.value = question.value = itemId.value = reply.value.threadId = ''
}
async function open(id: string) {
  application.value = current.value = undefined
  current.value = await api<Posting>('/postings/' + id)
  received.value = []
  if (owner.value) received.value = await allPages<Summary>('/postings/' + id + '/applications')
  else if (submitted.value) await inspect(submitted.value.applicationId)
  else {
    form.value = blank()
    answers.value = current.value.items.map(i => ({ itemId: i.itemId, state: i.state === 'EXCLUDED' ? 'EXCLUDED' : 'DISCUSS', text: '' }))
  }
}
function apply(p: Posting) {
  return run(async () => {
    if (answers.value.every(row => row.state === 'EXCLUDED')) {
      error.value = '작업할 항목을 한 개 이상 포함하거나 협의해 주세요.'
      return
    }
    const a = await send<Application>('/postings/' + p.postingId + '/applications', {
      ...form.value, availableStartDate: form.value.availableStartDate || null, postingRevisionId: p.postingRevisionId,
      answers: answers.value.map(row => ({ ...row, text: row.text.trim() || null })),
    })
    sent.value.unshift(a)
    await inspect(a.applicationId)
    message.value = '지원서를 제출했어요.'
  })
}
function select(a: Application, p: Posting) {
  return run(async () => {
    if (!(Date.parse(expires.value) > Date.now())) {
      error.value = '응답 기한은 현재 시각 이후로 정해 주세요.'
      return
    }
    offer.value = await send<Offer>('/postings/' + p.postingId + '/selection-offers', {
      ...basis(a), applicationId: a.applicationId, expectedPostingVersion: p.rowVersion, expiresAt: new Date(expires.value).toISOString(),
    })
  })
}
function decide(o: Offer, action: 'accept' | 'decline' | 'cancel') {
  return run(async () => {
    const body = action === 'accept' ? { postingRevisionId: o.postingRevisionId,
      applicationRevisionId: o.applicationRevisionId, expectedApplicationVersion: o.currentApplicationVersion } : {}
    offer.value = await send<Offer>('/selection-offers/' + o.offerId + '/' + action, body)
    await open(application.value!.postingId)
  })
}
function ask(a: Application) {
  return run(async () => {
    await send('/applications/' + a.applicationId + '/clarifications', { ...basis(a), itemId: itemId.value, question: question.value })
    await inspect(a.applicationId)
  })
}
function answer(a: Application, t: Thread) {
  return run(async () => {
    const { answer, proposedTerm, additionalAmountWon, additionalDays } = reply.value
    await send('/clarifications/' + t.threadId + '/replies', {
      ...basis(a), expectedVersion: t.rowVersion, answer, proposedTerm, additionalAmountWon, additionalDays,
    })
    await inspect(a.applicationId)
  })
}
onMounted(() => run(reload))
</script>

<template>
  <main class="account-page recruitment">
    <h1>공개 모집</h1>
    <RouterLink to="/intake">의뢰 작성과 공고 등록</RouterLink>
    <p v-if="error" role="alert">{{ error }} <RouterLink to="/profile">개발자 프로필</RouterLink></p>
    <p v-if="message" role="status">{{ message }}</p>
    <fieldset :disabled="busy">
      <nav>
        <button v-for="name in ['모집 공고','내 공고','내 지원']" :key="name" class="button" :class="{ primary: tab === name }"
          @click="tab = name; search = ''; run(reload)">{{ name }}</button>
        <button class="button" @click="run(reload)">목록 새로고침</button>
      </nav>
      <section v-if="!current" class="account-panel">
        <template v-if="tab === '내 지원'">
          <p v-if="!sent.length">제출한 지원서가 없어요.</p>
          <button v-for="a in sent" :key="a.applicationId" class="button" @click="run(() => open(a.postingId))">
            {{ postingTitles[a.postingId] ?? '공고 #' + a.postingId }} / {{ money(a.quoteAmountWon) }} / {{ labels[a.status] ?? a.status }}
          </button>
        </template>
        <template v-else>
          <label>공고 제목 검색<input v-model="search" type="search"></label>
          <p v-if="!listings.length">표시할 공고가 없어요.</p>
          <button v-for="p in listings" :key="p.postingId" class="button" @click="run(() => open(p.postingId))">
            {{ p.title }} / {{ labels[p.status] ?? p.status }} / {{ time(p.recruitDeadline) }}
          </button>
        </template>
      </section>
      <template v-else>
        <section class="account-panel">
          <h2>{{ current.title }}</h2>
          <p>{{ current.ownerNickname }} / {{ labels[current.status] ?? current.status }} / {{ time(current.recruitDeadline) }} 마감</p>
          <p>{{ current.brief }}</p>
          <p>예산 {{ current.budgetAmountWon == null ? '협의' : money(current.budgetAmountWon) }} / 희망 완료일 {{ current.desiredCompletionDate ?? '협의' }}</p>
          <p v-for="item in current.items" :key="item.itemId">{{ item.title }} ({{ labels[item.state] }}) — {{ item.text }}</p>
        </section>
        <section v-if="owner" class="account-panel">
          <h2>받은 지원서</h2>
          <p v-if="!received.length">아직 지원자가 없어요.</p>
          <button v-for="a in received" :key="a.applicationId" class="button" @click="run(() => inspect(a.applicationId))">{{ summary(a) }}</button>
        </section>
        <form v-else-if="!submitted && current.status === 'OPEN' && Date.parse(current.recruitDeadline) > Date.now()" class="account-panel" @submit.prevent="apply(current)">
          <h2>개발자로 지원하기</h2>
          <label>견적 (원)<input v-model.number="form.quoteAmountWon" required type="number" min="1" max="999999999999999"></label>
          <label>기간 (일)<input v-model.number="form.durationDays" required type="number" min="1"></label>
          <label>착수 가능일 (선택)<input v-model="form.availableStartDate" type="date"></label>
          <div v-for="(row,index) in answers" :key="row.itemId">
            <label>{{ title(row.itemId) }} 범위<select v-model="row.state" :disabled="current.items[index]?.state === 'EXCLUDED'">
              <option value="INCLUDED">포함</option><option value="EXCLUDED">제외</option><option value="DISCUSS">협의</option>
            </select></label>
            <label>구현 내용 또는 협의 사항<textarea v-model="row.text" :required="row.state === 'INCLUDED'" maxlength="2000"></textarea></label>
          </div>
          <label>작업 계획<textarea v-model.trim="form.workPlan" required maxlength="4000"></textarea></label>
          <label>추가 비용 조건<textarea v-model.trim="form.additionalCosts" required maxlength="4000"></textarea></label>
          <p>제출 시 현재 개발자 프로필과 지원 내용을 의뢰인에게 전달합니다.</p>
          <button class="button primary">지원서 제출</button>
        </form>
        <section v-if="application" class="account-panel">
          <h2>{{ summary(application) }}</h2>
          <PublicFeedback v-if="owner" :key="application.applicantId" :member="application.applicantId" label="지원자 프로필과 후기" />
          <p>착수 가능일 {{ application.availableStartDate ?? '협의' }}</p>
          <p>작업 계획 — {{ application.workPlan }}</p><p>추가 비용 — {{ application.additionalCosts }}</p>
          <p v-for="a in application.answers" :key="a.itemId">{{ title(a.itemId) }} / {{ labels[a.state] }} {{ a.text }}</p>
          <p v-if="application.postingRevisionId !== current.postingRevisionId">이전 공고에 제출된 지원서예요.</p>
          <article v-for="t in questions" :key="t.threadId">
            <strong>{{ title(t.itemId) }} — {{ t.question }}</strong>
            <p v-if="t.latestReply">{{ t.latestReply.answer }} / {{ t.latestReply.proposedTerm }} / 추가 {{ money(t.latestReply.additionalAmountWon) }}, {{ t.latestReply.additionalDays }}일</p>
            <template v-if="!owner && t.basisCurrent && !t.latestReply && t.status !== 'CANCELED'">
              <button v-if="reply.threadId !== t.threadId" class="button" @click="reply = { threadId: t.threadId, answer: '', proposedTerm: '', additionalAmountWon: 0, additionalDays: 0 }">답변 작성</button>
              <form v-else @submit.prevent="answer(application, t)">
                <label>답변<textarea v-model="reply.answer" required maxlength="4000"></textarea></label>
                <label>계약에 제안할 조건<textarea v-model="reply.proposedTerm" required maxlength="4000"></textarea></label>
                <label>추가 금액 (원)<input v-model.number="reply.additionalAmountWon" type="number" min="0" required></label>
                <label>추가 기간 (일)<input v-model.number="reply.additionalDays" type="number" min="0" required></label>
                <button class="button">답변 제출</button>
              </form>
            </template>
          </article>
          <p v-if="unresolved.length && !offer?.workspaceId">계약 전에 질문과 답변으로 범위를 결정해 주세요. 미정 항목 — {{ unresolved.map(i => i.title).join(', ') }}</p>
          <form v-if="owner && application.postingRevisionId === current.postingRevisionId && (!offer?.workspaceId || offer.basisCurrent) && ['SUBMITTED','ACCEPTED'].includes(application.status)" @submit.prevent="ask(application)">
            <label>질문할 항목<select v-model="itemId" required><option value="">선택</option>
              <option v-for="item in current.items" :key="item.itemId" :value="item.itemId">{{ item.title }}</option>
            </select></label>
            <label>지원자에게 확인할 내용<textarea v-model.trim="question" required maxlength="4000"></textarea></label>
            <button class="button">질문 보내기</button>
          </form>
          <p v-if="offer">선정 요청 {{ labels[offer.status] ?? offer.status }} / 응답 기한 {{ time(offer.expiresAt) }}</p>
          <p v-if="offer?.workspaceId && application.status === 'CLOSED'">협의 종료</p>
          <RouterLink v-else-if="offer?.workspaceId" :to="{ name: 'selected-contract', params: { id: application.applicationId } }">계약 협의 열기</RouterLink>
          <template v-else-if="offer?.status === 'PENDING'">
            <button v-if="owner" class="button" @click="decide(offer,'cancel')">선정 요청 취소</button>
            <template v-else>
              <button class="button primary" :disabled="!offer.basisCurrent || offer.currentApplicationVersion !== application.rowVersion" @click="decide(offer,'accept')">선정 수락하고 계약 협의 시작</button>
              <button class="button" @click="decide(offer,'decline')">선정 거절</button>
            </template>
          </template>
          <form v-else-if="owner && ['OPEN','EXPIRED'].includes(current.status) && application.status === 'SUBMITTED' && application.postingRevisionId === current.postingRevisionId" @submit.prevent="select(application,current)">
            <label>선정 응답 기한 (현지 시각)<input v-model="expires" type="datetime-local" required></label>
            <button class="button primary" :disabled="!!unresolved.length">선정 요청 보내기</button>
          </form>
        </section>
      </template>
    </fieldset>
  </main>
</template>

<style scoped>
.recruitment { width: min(740px, calc(100% - 2rem)); overflow-wrap: anywhere; }
fieldset, form, article, label { display: grid; gap: .65rem; min-width: 0; }
fieldset { border: 0; padding: 0; }
nav { display: flex; flex-wrap: wrap; gap: .5rem; }
.button { height: auto; white-space: normal; }
p { white-space: pre-wrap; }
article { padding-block: 1rem; border-top: 1px solid #dbe2eb; }
</style>

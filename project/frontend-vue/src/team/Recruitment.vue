<script setup lang="ts">
import DateInput from './DateInput.vue'
import { displayName } from "./display-label"
import HelpTip from "./HelpTip.vue"
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import { ArrowLeft, ArrowRight, PencilLine } from 'lucide-vue-next'
import { useRoute, useRouter } from 'vue-router'
import { isOpenForRecruitment } from './access'
import ApplicationMarker from './ApplicationMarker.vue'
import GalleryCard from './GalleryCard.vue'
import ComparisonPanel from './ComparisonPanel.vue'
import ApplicationReview from './ApplicationReview.vue'
import PostingReport from './PostingReport.vue'
import { useAuthStore } from './auth-store'
import RecruitmentApplicationForm from './RecruitmentApplicationForm.vue'
import RecruitmentPosting from './RecruitmentPosting.vue'
import { applicationState, type Posting } from './recruitment'
import PostingCard from './PostingCard.vue'
import { useRecruitment, type RecruitmentMode } from './useRecruitment'

const props = defineProps<{ mode: RecruitmentMode }>()
const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const id = (value: unknown) => typeof value === 'string' && /^[1-9][0-9]*$/.test(value) ? value : undefined
const headings: Record<RecruitmentMode, string> = { browse: '공고 탐색', applied: '내 지원', posted: '지원자 확인' }
const {
  application, offer, historicalOffer, current, owner, recruitmentStatus, sort, boardCursor, appliedSearch, loadBoard, submitted, hasProfile, canWrite, canRevise, canResubmit, canWithdraw, received, busy, message, error, search, listings, unresolved,
  expires, question, itemId, reply, answers, form, labels, applicationLabels, time, money, title, sent, postingTitles, questions,
  run, reload, inspect, open, close, apply, revise, withdraw, select, decide, ask, answer, cancelQuestion,
} = useRecruitment(props.mode, {
  postingId: id(props.mode === 'posted' ? route.params.id : route.query.posting),
  applicationId: id(route.query.application),
  invitationId: id(route.query.request),
  offerId: id(route.query.offer),
})
const applicationHeading = ref<InstanceType<typeof ApplicationReview>>()
const applicant = computed(() => received.value.find(row => row.applicationId === application.value?.applicationId))
const canAsk = computed(() => {
  const app = application.value
  return owner.value && canWrite.value && !!app && app.postingRevisionId === current.value?.postingRevisionId
    && (!offer.value?.workspaceId || offer.value.basisCurrent) && ['SUBMITTED','ACCEPTED'].includes(app.status)
})
const postingDetail = ref<HTMLElement>()
const applyButton = ref<HTMLButtonElement>()
const applicationForm = ref<HTMLElement>()
const errorNotice = ref<HTMLElement>()
const formOpen = ref(false)
const comparing = ref(false)
watch([() => current.value?.postingRevisionId, () => current.value?.rowVersion,
  () => received.value.some(row => row.status === 'SUBMITTED')], () => { comparing.value = false })
function daysLeft(value:string) {
  const now = Date.now(), end = Date.parse(value)
  if (!Number.isFinite(end)) return ''
  if (end <= now) return '기한 지남'
  const day = (ms:number) => Math.floor((ms + 9 * 3600000) / 86400000)
  const days = day(end) - day(now)
  return days ? 'D-' + days : 'D-Day · 오늘 마감'
}
const confirmed = ref(false)
const withdrawDialog = ref<HTMLDialogElement>()
const withdrawReason = ref('')
const mayApply = computed(() => props.mode === 'browse' && current.value
  && !owner.value && canWrite.value && !submitted.value && isOpenForRecruitment(current.value))

const guestMayApply = computed(() => props.mode === 'browse' && !auth.member && current.value && isOpenForRecruitment(current.value))
const canApply = computed(() => mayApply.value && hasProfile.value !== false)
const responsePriority: Partial<Record<string, number>> = { OFFERED: 0, RECONFIRM: 1 }
const orderedApplications = computed(() => [...sent.value].sort((a, b) =>
  (responsePriority[applicationState(a)] ?? 2) - (responsePriority[applicationState(b)] ?? 2)))

watch(() => current.value?.postingRevisionId, () => {
  formOpen.value = false
  confirmed.value = false
})

async function showPosting(id: string) {
  await run(() => open(id))
  await nextTick()
  if (current.value?.postingId === id) postingDetail.value?.focus()
}

function backToList() {
  if (route.query.posting || route.query.application || route.query.offer) {
    void router.replace({ name: props.mode === 'applied' ? 'applications' : 'recruitment' })
  } else {
    close()
  }
}

async function setFormOpen(open: boolean) {
  formOpen.value = open
  await nextTick()
  if (open) applicationForm.value?.focus()
  else applyButton.value?.focus()
}

async function submitApplication(posting: Posting) {
  if (canRevise.value) await revise(posting, confirmed.value)
  else await apply(posting)
  if (error.value) {
    await nextTick()
    errorNotice.value?.focus()
    return
  }
  if (application.value?.postingId !== posting.postingId) return
  formOpen.value = false
  confirmed.value = false
  await nextTick()
  applicationHeading.value?.focus()
}

function openWithdrawal() {
  withdrawReason.value = error.value = ''
  withdrawDialog.value?.showModal()
}

async function confirmWithdrawal() {
  await withdraw(withdrawReason.value)
  if (application.value?.status !== 'WITHDRAWN') return
  withdrawDialog.value?.close()
  formOpen.value = confirmed.value = false
  await nextTick()
  applicationHeading.value?.focus()
}

async function showApplication(id: string) {
  await run(async () => { await inspect(id) })
  if (error.value || application.value?.applicationId !== id) return
  await nextTick()
  applicationHeading.value?.focus()
}
async function prepareAiQuestion(appId: string, revisionId: string, postingRevisionId: string, selectedItem: string, suggestedQuestion: string) {
  await showApplication(appId)
  if (error.value || !owner.value || !canWrite.value || application.value?.applicationId !== appId
    || application.value.applicationRevisionId !== revisionId || current.value?.postingRevisionId !== postingRevisionId
    || !current.value.items.some(item => item.itemId === selectedItem)) return
  await applicationHeading.value?.compose(selectedItem, suggestedQuestion)
}

onMounted(async () => {
  await run(reload)
  if (route.query.offer && application.value) {
    await nextTick()
    applicationHeading.value?.focus()
  }
})
</script>

<template>
  <div class="recruitment">
    <header v-if="!current || mode === 'posted'" class="page-head">
      <h1>{{ headings[mode] }}</h1>
      <div class="actions"><template v-if="mode === 'posted'">
          <RouterLink :to="{ name: 'postings' }" class="text-link">내 공고</RouterLink>
          <RouterLink v-if="current?.status === 'OPEN'" :to="{ name: 'posting-recommendations', params: { id: current.postingId } }" class="text-link">AI 개발자 추천</RouterLink>
        </template>
        <button type="button" :disabled="busy" @click="run(reload)">새로고침</button>
      </div>
    </header>
    <p v-if="error" ref="errorNotice" class="error" role="alert" tabindex="-1">{{ error }} <RouterLink v-if="mode !== 'posted' && auth.member" to="/profile">개발자 프로필</RouterLink></p>
    <p v-if="message" class="message" role="status">{{ message }}</p>
    <fieldset class="recruitment-content" :disabled="busy">
      <section v-if="!current && mode !== 'posted'" class="recruitment-gallery">
        <template v-if="mode === 'applied'">
          <nav class="section-switch" aria-label="지원 관련 메뉴">
            <RouterLink :to="{ name: 'intake', query: { box: 'received' } }" class="button-link">받은 초대</RouterLink>
            <RouterLink :to="{ name: 'support-requests' }" class="button-link">받은 지원 요청</RouterLink>
          </nav>
          <p v-if="!busy && !sent.length">제출한 지원서가 없어요. <RouterLink :to="{ name:'recruitment' }" class="text-link">모집 공고 보기</RouterLink></p>
          <div v-else class="gallery-grid">
            <GalleryCard v-for="a in orderedApplications" :key="a.applicationId" kind="posting" heading="h2"
              :title="postingTitles[a.postingId] ?? '공고 #' + a.postingId" :badge="applicationLabels[applicationState(a)] ?? a.status" :badge-state="applicationState(a)">
              <p class="gallery-meta"><span>{{ money(a.quoteAmountWon) }}</span><span>{{ a.durationDays }}일</span></p>
              <p v-if="a.pendingSelection" class="muted">응답 기한
                <b class="selection-due">{{ daysLeft(a.pendingSelection.expiresAt) }}</b> <time :datetime="a.pendingSelection.expiresAt">{{ time(a.pendingSelection.expiresAt) }}</time>
              </p>
              <template #actions>
                <RouterLink v-if="a.pendingSelection" class="button-link primary"
                  :to="{ name: 'applications', query: { application: a.applicationId, offer: a.pendingSelection.offerId } }">
                  선정 요청 확인
                </RouterLink>
                <button v-else type="button" :class="{ primary: a.status === 'RECONFIRM' && canWrite }" @click="showPosting(a.postingId)">
                  {{ a.status === 'RECONFIRM' ? '변경된 공고 확인' : '지원서 보기' }}
                </button>
              </template>
            </GalleryCard>
          </div>
        </template>
        <template v-else>
          <div class="browse-controls panel">
            <div class="section-switch" role="group" aria-label="모집 상태">
              <button type="button" :aria-pressed="recruitmentStatus === 'OPEN'" @click="run(() => loadBoard('OPEN'))">모집 중</button>
              <button type="button" :aria-pressed="recruitmentStatus === 'ENDED'" @click="run(() => loadBoard('ENDED'))">마감·완료</button>
            </div>
            <form class="recruitment-search" role="search" @submit.prevent="run(() => loadBoard(recruitmentStatus))">
              <label><span class="sr-only">공고 검색</span><input v-model="search" maxlength="100" type="search" placeholder="공고 제목, 내용, 기능 검색"></label>
              <button type="submit" class="primary">검색</button>
            </form>
            <label class="sort-control"><span class="sr-only">정렬</span><select :value="sort" @change="run(() => loadBoard(recruitmentStatus, ($event.target as HTMLSelectElement).value as 'LATEST' | 'DEADLINE'))">
              <option value="LATEST">최신 등록순</option><option value="DEADLINE">마감 임박순</option>
            </select></label>
          </div>
          <p v-if="appliedSearch" class="muted search-context">‘{{ appliedSearch }}’ 검색 결과 <button type="button" class="text-link" @click="search = ''; run(() => loadBoard(recruitmentStatus))">검색 초기화</button></p>
          <p v-if="!busy && !listings.length" class="panel">{{ recruitmentStatus === 'OPEN' ? '조건에 맞는 모집 공고가 없어요.' : '볼 수 있는 마감·완료 공고가 없어요.' }}</p>
          <div v-else class="posting-grid">
            <PostingCard v-for="p in listings" :key="p.postingId" :posting="p" :mine="p.isMine"
              :to="p.isMine ? { name: 'posting-applicants', params: { id: p.postingId } } : undefined" @open="showPosting(p.postingId)">
              <template v-if="p.isMine || p.myApplication" #default>
                <RouterLink v-if="p.isMine" class="text-link" :to="{ name: 'posting-applicants', params: { id: p.postingId } }">
                  지원자 확인 <ArrowRight :size="15" aria-hidden="true" />
                </RouterLink>
                  <RouterLink v-if="p.myApplication" class="posting-application-link"
                    :to="{ name: 'applications', query: {
                      application: p.myApplication.applicationId, offer: p.myApplication.pendingSelection?.offerId,
                    } }">
                    <ApplicationMarker :status="applicationState(p.myApplication)" />
                    <ArrowRight :size="15" aria-hidden="true" />
                  </RouterLink>
              </template>
            </PostingCard>
          </div>
          <div v-if="boardCursor" class="load-more"><button type="button" :disabled="busy" @click="run(() => loadBoard(recruitmentStatus, sort, true))">공고 더 보기</button></div>
        </template>
      </section>
      <template v-if="current">
        <button v-if="mode !== 'posted'" class="posting-back" type="button" @click="backToList">
          <ArrowLeft :size="16" aria-hidden="true" />{{ mode === 'applied' ? '지원 목록' : '공고 목록' }}
        </button>
        <div ref="postingDetail" tabindex="-1" role="region" :aria-label="current.title">
          <RecruitmentPosting :posting="current" :labels="labels" :heading="mode === 'posted' ? 'h2' : 'h1'"
            :budget="current.budgetAmountWon == null ? '협의' : money(current.budgetAmountWon)"
            :deadline="time(current.recruitDeadline)">
            <template #status>
              <ApplicationMarker v-if="mode === 'browse' && submitted" :status="applicationState(submitted)" />
            </template>
            <template #report>
              <PostingReport v-if="mode === 'browse' && !owner && auth.member?.accountType === 'USER'"
                :key="current.postingId + ':' + current.postingRevisionId" :posting-id="current.postingId" :revision-id="current.postingRevisionId" />
            </template>
            <template v-if="mode !== 'posted' && (owner || mayApply || canRevise || submitted || guestMayApply)" #action>
              <RouterLink v-if="guestMayApply" :to="{ name: 'login', query: { next: '/recruitment?posting=' + current.postingId } }" class="button-link primary">로그인하고 지원하기</RouterLink>
              <RouterLink v-else-if="owner" :to="{ name: 'posting-applicants', params: { id: current.postingId } }" class="button-link">지원자 확인</RouterLink>
              <RouterLink v-else-if="mayApply && hasProfile === false" :to="{ name: 'profile' }" class="button-link primary">개발자 프로필 작성</RouterLink>
              <button v-else-if="canApply || canRevise" ref="applyButton" class="primary" type="button"
                :aria-expanded="formOpen" aria-controls="recruitment-application-form"
                @click="setFormOpen(!formOpen)">
                <PencilLine v-if="canRevise && !formOpen" :size="16" aria-hidden="true" />
                {{ formOpen ? '공고 보기' : canResubmit ? '지원서 다시 제출' : canRevise ? '지원서 수정' : '지원하기' }}
              </button>
            </template>
          </RecruitmentPosting>
        </div>
        <section v-if="mode === 'posted'" class="recruitment-gallery">
          <div class="review-heading">
            <ComparisonPanel v-model:expanded="comparing" :key="current.postingRevisionId + ':' + current.rowVersion"
              :posting="current" :applications="received" :can-write="canWrite" @inspect="showApplication" @clarify="prepareAiQuestion" />
          </div>
          <p v-if="!received.length">아직 지원자가 없어요.</p>
          <div v-else-if="!comparing && (received.length > 1 || !application)" class="applicant-list">
            <button v-for="a in received" :key="a.applicationId" type="button" class="applicant-row"
              :aria-pressed="application?.applicationId === a.applicationId" @click="showApplication(a.applicationId)">
              <strong>{{ displayName(a.applicantNickname || '개발자 #' + a.applicantId) }}</strong>
              <span>{{ money(a.quoteAmountWon) }} · {{ a.durationDays }}일</span>
              <span class="badge" :data-state="applicationState(a)">{{ applicationLabels[applicationState(a)] ?? a.status }}</span>
              <span v-if="a.pendingSelection" class="selection-due">
                <b>{{ daysLeft(a.pendingSelection.expiresAt) }}</b>
                <time :datetime="a.pendingSelection.expiresAt">응답 기한 {{ time(a.pendingSelection.expiresAt) }}</time>
              </span>
              <span>{{ application?.applicationId === a.applicationId ? '보고 있는 지원서' : '지원서 보기' }}</span>
            </button>
          </div>
        </section>
        <section v-if="canApply || canRevise" v-show="formOpen" id="recruitment-application-form" ref="applicationForm"
          class="application-entry" tabindex="-1" aria-label="지원서 작성">
          <RecruitmentApplicationForm v-model="form" v-model:answers="answers" v-model:confirmed="confirmed"
            :key="current.postingRevisionId" :posting="current" :requires-confirmation="canRevise" :reconfirming="canResubmit"
            @submit="submitApplication(current)" @close="setFormOpen(false)" />
        </section>
        <section v-if="application && !formOpen && !comparing" class="account-panel submitted-review">
          <ApplicationReview ref="applicationHeading" :key="application.applicationId" :application="application"
            :target-date="current.desiredCompletionDate" :nickname="applicant?.applicantNickname" :owner="owner" :offered="offer?.status === 'PENDING'"
            :can-withdraw="canWithdraw" :can-ask="canAsk" :can-write="canWrite" :unresolved="unresolved"
            :questions="questions" :title="title" :money="money" v-model:question="question" v-model:item-id="itemId" v-model:reply="reply"
            @withdraw="openWithdrawal" @cancel="cancelQuestion(application, $event)" @ask="ask(application)"
            @answer="answer(application, $event)" @refresh="showApplication(application.applicationId)">
            <p v-if="application.status === 'RECONFIRM' && !owner">
              {{ canResubmit ? '공고가 바뀌었어요. 달라진 조건을 확인하고 지원서를 다시 제출해 주세요.' : '공고가 바뀌었어요. 지원서가 새 조건에 맞는지 확인해 주세요.' }}
            </p>
            <p v-else-if="application.postingRevisionId !== current.postingRevisionId">이전 공고에 제출된 지원서예요.</p>
          </ApplicationReview>
          <section v-if="historicalOffer" aria-label="이전 선정 요청">
            <p>이전 선정 요청 {{ labels[historicalOffer.status] ?? historicalOffer.status }}</p>
            <p class="muted">응답 기한 {{ time(historicalOffer.expiresAt) }}</p>
            <button class="button" type="button" @click="showApplication(application.applicationId)">현재 선정 상태 보기</button>
          </section>
          <template v-else>
            <div v-if="offer" class="offer-status">
              <strong>선정 요청</strong><span class="badge" :data-state="offer.status">{{ labels[offer.status] ?? offer.status }}</span>
              <template v-if="offer.status === 'PENDING'">
                <span class="selection-due">
                  <b>{{ daysLeft(offer.expiresAt) }}</b>
                  <time :datetime="offer.expiresAt">응답 기한 {{ time(offer.expiresAt) }}</time>
                </span>
              </template>
            </div>
            <p v-if="offer?.workspaceId && application.status === 'CLOSED'">협의 종료</p>
            <RouterLink v-else-if="offer?.workspaceId" :to="{ name: 'selected-contract', params: { id: application.applicationId }, query: { workspace: offer.workspaceId } }">계약 협의 열기</RouterLink>
            <div v-else-if="offer?.status === 'PENDING'" class="actions offer-actions">
              <button v-if="owner" class="button" @click="decide(offer,'cancel')">선정 요청 취소</button>
              <template v-else>
                <button class="button primary" :disabled="!canWrite || !offer.basisCurrent || offer.currentApplicationVersion !== application.rowVersion" @click="decide(offer,'accept')">선정 요청 수락하고 계약 협의하기</button>
                <button class="button" @click="decide(offer,'decline')">선정 거절</button>
              </template>
            </div>
            <form v-else-if="mode === 'posted' && canWrite && !unresolved.length && ['OPEN','EXPIRED'].includes(current.status) && application.status === 'SUBMITTED' && application.postingRevisionId === current.postingRevisionId" class="selection-action" @submit.prevent="select(application,current)">
              <div><h3><HelpTip label="선정 요청"><template #anchor>선정 요청</template>지원자가 요청을 수락하면 모집이 끝나고 계약 협의가 시작돼요.</HelpTip></h3></div>
              <label>응답 기한<DateInput aria-label="응답 기한" v-model="expires" type="datetime-local" required /></label>
              <button class="button primary">선정 요청 보내기</button>
            </form>
          </template>
        </section>
      </template>
    </fieldset>
    <dialog ref="withdrawDialog" class="modal" aria-labelledby="withdraw-application-title" @cancel="busy && $event.preventDefault()">
      <form class="fields" @submit.prevent="confirmWithdrawal">
        <h2 id="withdraw-application-title">지원을 철회할까요?</h2>
        <strong class="withdraw-warning">이 공고에 다시 지원할 수 없어요.</strong>
        <div class="reason-heading"><label for="withdraw-reason">철회 사유</label> <HelpTip label="철회 사유">철회 사유는 내부 기록으로만 남아요.</HelpTip></div>
        <textarea id="withdraw-reason" v-model.trim="withdrawReason" required maxlength="900" rows="3" :disabled="busy" autofocus />
        <p v-if="error" role="alert" class="error">{{ error }}</p>
        <div class="actions">
          <button type="button" :disabled="busy" @click="withdrawDialog?.close()">닫기</button>
          <button type="submit" class="danger-outline" :disabled="busy || !withdrawReason">지원 철회하기</button>
        </div>
      </form>
    </dialog>
  </div>
</template>

<style scoped>
.recruitment { overflow-wrap: anywhere; }
.recruitment-gallery { display: grid; gap: 14px; margin-bottom: 18px; }
.recruitment-search { display:flex; align-items:end; gap:8px; flex:1 1 300px; }
.recruitment-search label { flex:1; min-width:0; }
.sort-control { min-width: 150px; }
.search-context { display:flex; gap: 12px; align-items:center; margin-bottom: 14px; }
.load-more { display:flex; justify-content:center; margin: 24px 0; }
.recruitment-content, .account-panel form { display: grid; gap: .65rem; min-width: 0; }
.recruitment-content { border: 0; margin: 0; padding: 0; }
.recruitment .posting-back { justify-self: start; gap: 6px; padding-inline: 0; border: 0; background: transparent; }
.posting-back:hover { color: var(--blue-dark); }
.browse-controls { display: flex; align-items: end; flex-wrap: wrap; justify-content: space-between; gap: 12px; margin-bottom: 14px; }
.browse-controls .section-switch { border: 0; padding: 0; margin: 0; }
.account-panel .selection-action { display: flex; align-items: end; flex-wrap: wrap; gap: 14px; border-top: 1px solid var(--border); padding-top: 16px; }
.selection-action > div { flex: 1 1 280px; }
.selection-action label { max-width: 100%; }
.review-heading { min-width: 0; }
.review-heading .comparison { width: 100%; margin: 0; padding: 0; border: 0; }
.applicant-list { display: grid; gap: 6px; }
button.applicant-row { padding: 13px 16px; justify-content: start; text-align: left; flex-wrap: wrap; gap: 10px 18px; }
.applicant-row strong { flex: 1 1 140px; }
.applicant-row[aria-pressed="true"] { border-color: var(--primary); background: var(--soft); }
.posting-application-link { width: 100%; display: flex; align-items: center; justify-content: space-between; gap: 10px; padding-top: 11px; border-top: 1px solid var(--border); }
.posting-application-link:hover { color: var(--primary-hover); text-decoration: underline; text-underline-offset: 3px; }
.application-entry { scroll-margin-top: 16px; }
.account-panel { min-width: 0; }
.browse-controls .section-switch { flex:1 0 100%; }
.browse-controls .recruitment-search { min-width:0; }
.browse-controls :is(select,button,input) { min-height:44px; }
@media(max-width:640px) { .sort-control { margin-left:auto; } }
.browse-controls { display:grid; grid-template-columns:minmax(0,1fr) auto; gap:16px; align-items:center; }
.browse-controls .section-switch { grid-row:2; grid-column:1/-1; }
.browse-controls .recruitment-search { grid-column:1; grid-row:1; }
.browse-controls .sort-control { grid-column:2; grid-row:1; }
.recruitment .page-head .actions { gap:20px; }
.offer-status .selection-due { margin-left:auto; }
.offer-status .selection-due b { font-size:19px; }
.withdraw-warning { color:var(--red-text); font-size:16px; }
@media(max-width:620px) { .browse-controls {grid-template-columns:minmax(0,1fr);gap:12px;} .browse-controls .sort-control {grid-row:3; grid-column:1; min-width:0;} .offer-status .selection-due { margin-left:0; width:100%; } }
.team-app .recruitment > .page-head { gap:18px 32px; padding-bottom:18px; }
.team-app .recruitment > .page-head .actions { gap:14px 22px; }
.team-app dialog[aria-labelledby=withdraw-application-title] .fields { gap:16px; }
.team-app .withdraw-warning { padding:12px 14px; border-radius:9px; background:#fff1ef; color:#953329; font-size:15px; }
#withdraw-reason { margin-top:-10px; }
.team-app .reason-heading { display:flex; align-items:center; gap:4px; }
.team-app .reason-heading label { width:auto; margin:0; }
.team-app .submitted-review { margin-top:20px; gap:18px; }
.team-app .submitted-review .offer-status { display:flex; align-items:center; gap:10px 16px; flex-wrap:wrap; margin-top:12px; padding:20px; border-radius:12px; background:var(--soft); }
.team-app .submitted-review .offer-status:has(.selection-due) { background:#f1f6ff; }
.team-app .submitted-review .offer-status > strong { font-size:19px; }
.submitted-review .offer-actions { margin-top:14px; justify-content:flex-end; }
.team-app .account-panel .selection-action { align-items:center; gap:16px 24px; padding-top:24px; }
.selection-action > div { flex-basis:100%; }
.selection-action h3 { margin:0; }
.team-app .selection-action label,.selection-due { display:flex; flex-wrap:wrap; gap:8px 14px; align-items:center; }
.selection-action input { width:auto; max-width:100%; min-width:0; }
.selection-action button { margin-left:auto; }
.selection-due b,b.selection-due { display:inline-block; color:#184ca3; padding:4px 10px; background:#e8f1ff; border-radius:8px; font-variant-numeric:tabular-nums; }
.selection-due time { color:#425269; font-size:14px; }
</style>

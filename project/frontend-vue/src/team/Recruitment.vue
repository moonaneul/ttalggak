<script setup lang="ts">
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import { ArrowLeft, ArrowRight } from 'lucide-vue-next'
import { useRoute, useRouter } from 'vue-router'
import { isOpenForRecruitment } from './access'
import ApplicationMarker from './ApplicationMarker.vue'
import GalleryCard from './GalleryCard.vue'
import ComparisonPanel from './ComparisonPanel.vue'
import PublicFeedback from './PublicFeedback.vue'
import PostingReport from './PostingReport.vue'
import { useAuthStore } from './auth-store'
import RecruitmentApplicationForm from './RecruitmentApplicationForm.vue'
import RecruitmentPosting from './RecruitmentPosting.vue'
import { applicationState, type Posting } from './recruitment'
import { postingState } from './policy-api'
import { referenceProjects } from './reference-api'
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
const portfolio = (app: { applicantId: string; applicationId: string }) => ({
  name: 'developer-portfolio', params: { memberId: app.applicantId }, query: { application: app.applicationId },
})
const applicationHeading = ref<HTMLElement>()
const questionDetails = ref<HTMLDetailsElement>()
const questionText = ref<HTMLTextAreaElement>()
const postingDetail = ref<HTMLElement>()
const applyButton = ref<HTMLButtonElement>()
const applicationForm = ref<HTMLElement>()
const errorNotice = ref<HTMLElement>()
const formOpen = ref(false)
const hasReferenceCases = ref(false)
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
    || !current.value.items.some(item => item.itemId === selectedItem) || !questionDetails.value) return
  itemId.value = selectedItem
  question.value = suggestedQuestion
  questionDetails.value.open = true
  await nextTick()
  questionText.value?.focus()
}

onMounted(async () => {
  if (props.mode === 'browse') {
    void referenceProjects('', undefined, 1)
      .then(page => { hasReferenceCases.value = page.items.length > 0 })
      .catch(() => { hasReferenceCases.value = false })
  }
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
      <div>
        <h1>{{ headings[mode] }}</h1>
        <div v-if="mode === 'posted'" class="actions">
          <RouterLink :to="{ name: 'postings' }" class="text-link">내 공고</RouterLink>
          <RouterLink v-if="current?.status === 'OPEN'" :to="{ name: 'posting-recommendations', params: { id: current.postingId } }" class="text-link">AI 개발자 추천</RouterLink>
        </div>
      </div>
      <div class="actions">
        <RouterLink v-if="hasReferenceCases" :to="{ name: 'reference-projects' }" class="button-link">과거 사업 참고 사례</RouterLink>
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
          <p v-if="!busy && !sent.length">제출한 지원서가 없어요.</p>
          <div v-else class="gallery-grid">
            <GalleryCard v-for="a in orderedApplications" :key="a.applicationId" kind="posting" heading="h2"
              :title="postingTitles[a.postingId] ?? '공고 #' + a.postingId" :badge="applicationLabels[applicationState(a)] ?? a.status" :badge-state="applicationState(a)">
              <p class="gallery-meta"><span>{{ money(a.quoteAmountWon) }}</span><span>{{ a.durationDays }}일</span></p>
              <p v-if="a.pendingSelection" class="muted">응답 기한
                <time :datetime="a.pendingSelection.expiresAt">{{ time(a.pendingSelection.expiresAt) }}</time>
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
              <button type="button" :aria-pressed="recruitmentStatus === 'ENDED'" @click="run(() => loadBoard('ENDED'))">모집 마감·완료</button>
            </div>
            <form class="recruitment-search" role="search" @submit.prevent="run(() => loadBoard(recruitmentStatus))">
              <label>공고 검색<input v-model="search" maxlength="100" type="search" placeholder="제목, 설명, 필요한 기능"></label>
              <button type="submit" class="primary">검색</button>
            </form>
            <label class="sort-control">정렬<select :value="sort" @change="run(() => loadBoard(recruitmentStatus, ($event.target as HTMLSelectElement).value as 'LATEST' | 'DEADLINE'))">
              <option value="LATEST">최신 등록순</option><option value="DEADLINE">모집 마감 가까운 순</option>
            </select></label>
          </div>
          <p v-if="appliedSearch" class="muted search-context">‘{{ appliedSearch }}’ 검색 결과 <button type="button" class="text-link" @click="search = ''; run(() => loadBoard(recruitmentStatus))">검색 초기화</button></p>
          <p v-if="!busy && !listings.length" class="panel">{{ recruitmentStatus === 'OPEN' ? '조건에 맞는 모집 공고가 없어요.' : '볼 수 있는 마감·완료 공고가 없어요.' }}</p>
          <div v-else class="gallery-grid">
            <GalleryCard v-for="p in listings" :key="p.postingId" kind="posting" heading="h2"
              :title="p.title" :badge="postingState(p.status)" :badge-state="p.status">
              <p class="gallery-meta">
                <span>{{ p.budgetAmountWon == null ? '예산 협의' : money(p.budgetAmountWon) }}</span>
                <span v-if="p.status === 'OPEN' && p.recruitDeadline">
                  모집 마감 <time :datetime="p.recruitDeadline">{{ time(p.recruitDeadline) }}</time>
                </span>
              </p>
              <template #actions>
                <div class="posting-card-actions">
                  <RouterLink v-if="p.isMine" :to="{ name: 'posting-applicants', params: { id: p.postingId } }" class="button-link">
                    내 공고 지원자 확인 <ArrowRight :size="15" aria-hidden="true" />
                  </RouterLink>
                  <button v-else type="button" @click="showPosting(p.postingId)">
                    공고 보기 <ArrowRight :size="15" aria-hidden="true" />
                  </button>
                  <RouterLink v-if="p.myApplication" class="posting-application-link"
                    :to="{ name: 'applications', query: {
                      application: p.myApplication.applicationId, offer: p.myApplication.pendingSelection?.offerId,
                    } }">
                    <ApplicationMarker :status="applicationState(p.myApplication)" />
                    <ArrowRight :size="15" aria-hidden="true" />
                  </RouterLink>
                </div>
              </template>
            </GalleryCard>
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
            <template v-if="mode !== 'posted' && (owner || mayApply || canRevise || submitted || guestMayApply)" #action>
              <ApplicationMarker v-if="mode === 'browse' && submitted" :status="applicationState(submitted)" />
              <RouterLink v-if="guestMayApply" :to="{ name: 'login', query: { next: '/recruitment?posting=' + current.postingId } }" class="button-link primary">로그인하고 지원하기</RouterLink>
              <RouterLink v-else-if="owner" :to="{ name: 'posting-applicants', params: { id: current.postingId } }" class="button-link">지원자 확인</RouterLink>
              <RouterLink v-else-if="mayApply && hasProfile === false" :to="{ name: 'profile' }" class="button-link primary">개발자 프로필 작성</RouterLink>
              <button v-else-if="canApply || canRevise" ref="applyButton" class="primary" type="button"
                :aria-expanded="formOpen" aria-controls="recruitment-application-form"
                @click="setFormOpen(!formOpen)">{{ formOpen ? '지원서 접기' : canResubmit ? '지원서 다시 제출' : canRevise ? '지원서 수정' : '지원하기' }}</button>
            </template>
          </RecruitmentPosting>
          <PostingReport v-if="mode === 'browse' && !owner && auth.member?.accountType === 'USER'"
            :key="current.postingId + ':' + current.postingRevisionId" :posting-id="current.postingId" :revision-id="current.postingRevisionId" />
        </div>
        <section v-if="mode === 'posted'" class="recruitment-gallery">
          <h2>받은 지원서 <span class="badge">{{ received.length }}건</span></h2>
          <ComparisonPanel :key="current.postingRevisionId + ':' + current.rowVersion"
            :posting="current" :applications="received" :can-write="canWrite" @inspect="showApplication" @clarify="prepareAiQuestion" />
          <p v-if="!received.length">아직 지원자가 없어요.</p>
          <div v-else class="gallery-grid">
            <GalleryCard v-for="a in received" :key="a.applicationId" kind="developer"
              :title="a.applicantNickname || '지원자'" :badge="applicationLabels[applicationState(a)] ?? a.status" :badge-state="applicationState(a)">
              <p class="gallery-meta"><span>{{ money(a.quoteAmountWon) }}</span><span>{{ a.durationDays }}일</span></p>
              <p v-if="a.pendingSelection" class="muted">응답 기한
                <time :datetime="a.pendingSelection.expiresAt">{{ time(a.pendingSelection.expiresAt) }}</time>
              </p>
              <template #actions>
                <button type="button" :class="{ 'active-application': application?.applicationId === a.applicationId }"
                  @click="showApplication(a.applicationId)">{{ a.pendingSelection ? '선정 요청 보기' : '지원서 보기' }}</button>
                <RouterLink :to="portfolio(a)" class="text-link">프로필·프로젝트</RouterLink>
              </template>
            </GalleryCard>
          </div>
        </section>
        <section v-if="canApply || canRevise" v-show="formOpen" id="recruitment-application-form" ref="applicationForm"
          class="application-entry" tabindex="-1" aria-label="지원서 작성">
          <RecruitmentApplicationForm v-model="form" v-model:answers="answers" v-model:confirmed="confirmed"
            :items="current.items" :requires-confirmation="canRevise" :reconfirming="canResubmit"
            @submit="submitApplication(current)" @close="setFormOpen(false)" />
        </section>
        <section v-if="application" class="account-panel">
          <h2 ref="applicationHeading" tabindex="-1">
            {{ owner ? application.profileSnapshot?.headline || '개발자 #' + application.applicantId : '내 지원서' }}
          </h2>
          <ApplicationMarker v-if="!owner" :status="offer?.status === 'PENDING' ? 'OFFERED' : applicationState(application)" />
          <dl class="facts">
            <div><dt>제안 금액</dt><dd>{{ money(application.quoteAmountWon) }}</dd></div>
            <div><dt>예상 기간</dt><dd>{{ application.durationDays }}일</dd></div>
            <div><dt>착수 가능일</dt><dd>{{ application.availableStartDate ?? '협의' }}</dd></div>
          </dl>
          <RouterLink :to="{ name: 'application-history', params: { applicationId: application.applicationId } }"
            class="text-link">지원서 제출 이력</RouterLink>
          <button v-if="canWithdraw" type="button" class="danger-outline" @click="openWithdrawal">지원 철회</button>
          <RouterLink v-if="owner" :to="portfolio(application)" class="text-link">프로필·프로젝트</RouterLink>
          <PublicFeedback v-if="owner" :key="application.applicantId" :member="application.applicantId" label="공개 후기" />
          <div class="proposal-summary">
            <h3>작업 계획</h3><p class="preserve">{{ application.workPlan }}</p>
            <h3>추가 비용</h3><p class="preserve">{{ application.additionalCosts || '없음' }}</p>
          </div>
          <details v-if="application.answers.length" class="proposal-summary">
            <summary>요구사항별 제안</summary>
            <ul class="proposal-answers">
              <li v-for="a in application.answers" :key="a.itemId">
                <strong>{{ title(a.itemId) }}</strong> <span class="badge">{{ labels[a.state] }}</span><p v-if="a.text" class="preserve">{{ a.text }}</p>
              </li>
            </ul>
          </details>
          <p v-if="application.status === 'RECONFIRM' && !owner">
            {{ canResubmit ? '공고가 변경됐어요. 최신 요구사항을 확인하고 지원서를 다시 제출해 주세요.' : '이 지원서는 최신 공고에서 재확인이 필요해요.' }}
          </p>
          <p v-else-if="application.postingRevisionId !== current.postingRevisionId">이전 공고에 제출된 지원서예요.</p>
          <article v-for="t in questions" :key="t.threadId" class="clarification">
            <header class="section-heading">
              <strong>{{ title(t.itemId) }}</strong>
              <span class="badge" :data-state="t.status === 'OPEN' ? 'PENDING' : t.status">{{ t.status === 'CANCELED' ? '취소됨' : t.latestReply ? '답변 완료' : '답변 대기' }}</span>
            </header>
            <p class="preserve">{{ t.question }}</p>
            <button v-if="owner && canWrite && t.basisCurrent && t.status === 'OPEN'" class="danger-outline question-cancel"
              type="button" @click="cancelQuestion(application, t)">질문 취소</button>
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
          <p v-if="unresolved.length && application.status === 'SUBMITTED' && !offer?.workspaceId">계약 전에 질문과 답변으로 범위를 결정해 주세요. 미정 항목 — {{ unresolved.map(i => i.title).join(', ') }}</p>
          <details v-if="owner && application.postingRevisionId === current.postingRevisionId && (!offer?.workspaceId || offer.basisCurrent) && ['SUBMITTED','ACCEPTED'].includes(application.status)" ref="questionDetails" class="question-form">
            <summary>지원자에게 질문하기</summary>
          <form @submit.prevent="ask(application)">
            <label>질문할 항목<select v-model="itemId" required><option value="">선택</option>
              <option v-for="item in current.items" :key="item.itemId" :value="item.itemId">{{ item.title }}</option>
            </select></label>
            <label>지원자에게 확인할 내용<textarea ref="questionText" v-model.trim="question" required maxlength="4000"></textarea></label>
            <button class="button">질문 보내기</button>
          </form>
          </details>
          <section v-if="historicalOffer" aria-label="이전 선정 요청">
            <p>이전 선정 요청 {{ labels[historicalOffer.status] ?? historicalOffer.status }}</p>
            <p class="muted">응답 기한 {{ time(historicalOffer.expiresAt) }}</p>
            <button class="button" type="button" @click="showApplication(application.applicationId)">현재 선정 상태 보기</button>
          </section>
          <template v-else>
            <p v-if="offer">선정 요청 {{ labels[offer.status] ?? offer.status }} / 응답 기한 {{ time(offer.expiresAt) }}</p>
            <p v-if="offer?.workspaceId && application.status === 'CLOSED'">협의 종료</p>
            <RouterLink v-else-if="offer?.workspaceId" :to="{ name: 'selected-contract', params: { id: application.applicationId }, query: { workspace: offer.workspaceId } }">계약 협의 열기</RouterLink>
            <template v-else-if="offer?.status === 'PENDING'">
              <button v-if="owner" class="button" @click="decide(offer,'cancel')">선정 요청 취소</button>
              <template v-else>
                <button class="button primary" :disabled="!canWrite || !offer.basisCurrent || offer.currentApplicationVersion !== application.rowVersion" @click="decide(offer,'accept')">선정 수락하고 계약 협의 시작</button>
                <button class="button" @click="decide(offer,'decline')">선정 거절</button>
              </template>
            </template>
            <form v-else-if="mode === 'posted' && canWrite && ['OPEN','EXPIRED'].includes(current.status) && application.status === 'SUBMITTED' && application.postingRevisionId === current.postingRevisionId" class="selection-action" @submit.prevent="select(application,current)">
              <div><h3>이 개발자에게 맡기기</h3><p class="muted">개발자가 요청을 수락하면 모집이 완료되고 계약 협의가 열려요.</p></div>
              <label>응답 기한<input v-model="expires" type="datetime-local" required></label>
              <button class="button primary" :disabled="!!unresolved.length">선정 요청 보내기</button>
            </form>
          </template>
        </section>
      </template>
    </fieldset>
    <dialog ref="withdrawDialog" class="modal" aria-labelledby="withdraw-application-title" @cancel="busy && $event.preventDefault()">
      <form class="fields" @submit.prevent="confirmWithdrawal">
        <h2 id="withdraw-application-title">지원을 철회할까요?</h2>
        <p>철회하면 이 공고에 다시 지원할 수 없어요.</p>
        <label>철회 사유<textarea v-model.trim="withdrawReason" required maxlength="900" rows="3" :disabled="busy" autofocus /></label>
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
.recruitment-content, .account-panel form, .clarification { display: grid; gap: .65rem; min-width: 0; }
.recruitment-content { border: 0; margin: 0; padding: 0; }
.recruitment .posting-back { justify-self: start; gap: 6px; padding-inline: 0; border: 0; background: transparent; }
.posting-back:hover { color: var(--blue-dark); }
.browse-controls { display: flex; align-items: end; flex-wrap: wrap; justify-content: space-between; gap: 12px; margin-bottom: 14px; }
.browse-controls .section-switch { border: 0; padding: 0; margin: 0; }
.selection-action, .proposal-summary { border-top: 1px solid var(--border); padding-top: 14px; }
.selection-action input { max-width: 300px; }
.selection-action button { justify-self: start; }
.proposal-summary h3 { margin-block: 0 6px; }
.proposal-summary p + h3 { margin-top: 12px; }
.proposal-answers { padding-inline-start: 18px; display: grid; gap: 9px; }
.posting-card-actions { display: grid; width: 100%; gap: 12px; justify-items: start; }
.posting-application-link { width: 100%; display: flex; align-items: center; justify-content: space-between; gap: 10px; padding-top: 11px; border-top: 1px solid var(--border); }
.posting-application-link:hover { color: var(--primary-hover); text-decoration: underline; text-underline-offset: 3px; }
.application-entry { scroll-margin-top: 16px; }
.account-panel { width: min(100%, 760px); }
.account-panel p { white-space: pre-wrap; }
.clarification { padding-block: 1rem; border-top: 1px solid var(--border); }
.active-application { background: var(--blue-light); border-color: var(--blue); }
.question-cancel, .question-form button { justify-self: start; }
.question-form > summary { font-weight: 650; margin-bottom: 8px; }
</style>

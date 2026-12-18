<script setup lang="ts">
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import { ArrowLeft, ArrowRight, Search } from 'lucide-vue-next'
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
import { applicationRoute, applicationState, type Posting } from './recruitment'
import { postingState } from './policy-api'
import { useRecruitment, type RecruitmentMode } from './useRecruitment'

const props = defineProps<{ mode: RecruitmentMode; detailId?: string }>()
const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const id = (value: unknown) => typeof value === 'string' && /^[1-9][0-9]{0,18}$/.test(value) ? value : undefined
const postingId = id(props.detailId ?? (props.mode === 'posted' ? route.params.id : route.query.posting))
const headings: Record<RecruitmentMode, string> = { browse: '공고 탐색', applied: '내 지원', posted: '지원자 확인' }
const {
  guest, publicOnly, failureCode, directInstead, prepareDirectApplication, expandedResults, searchError, searchDetails,
  application, offer, historicalOffer, current, owner, recruitmentStatus, sort, boardCursor, loadBoard, submitted, hasProfile, canWrite, canRevise, canResubmit, canWithdraw, received, busy, message, error, search, listings, unresolved,
  expires, question, itemId, reply, answers, form, labels, applicationLabels, time, money, title, sent, postingTitles, questions,
  run, reload, inspect, open, close, apply, revise, withdraw, select, decide, ask, answer, cancelQuestion,
} = useRecruitment(props.mode, {
  postingId,
  applicationId: id(route.query.application),
  invitationId: props.detailId ? undefined : id(route.query.request),
  offerId: id(route.query.offer),
})
const detailView = computed(() => !!props.detailId || (publicOnly.value && !!postingId))
const portfolio = (app: { applicantId: string; applicationId: string }) => ({
  name: 'developer-portfolio', params: { memberId: app.applicantId }, query: { application: app.applicationId },
})
const filterInput = ref<HTMLInputElement>()
const lastCard = ref('')
const applicationHeading = ref<HTMLElement>()
async function clearSearch() {
  search.value = ''
  await nextTick()
  filterInput.value?.focus()
}
const postingDetail = ref<HTMLElement>()
const applyButton = ref<HTMLButtonElement>()
const applicationForm = ref<HTMLElement>()
const errorNotice = ref<HTMLElement>()
const formOpen = ref(false)
const confirmed = ref(false)
const withdrawDialog = ref<HTMLDialogElement>()
const withdrawReason = ref('')
const routesUnavailable = computed(() => current.value?.matchingRoutes?.length === 0)
const mayApply = computed(() => !routesUnavailable.value && props.mode === 'browse' && current.value
  && !owner.value && canWrite.value && !submitted.value && isOpenForRecruitment(current.value))
const showAction = computed(() => {
  if (props.mode === 'posted' || !current.value) return false
  if (publicOnly.value) return guest.value && !routesUnavailable.value && isOpenForRecruitment(current.value)
  return owner.value || mayApply.value || canRevise.value || !!submitted.value
})

const needsProfile = computed(() => mayApply.value && hasProfile.value === false)
const responsePriority: Partial<Record<string, number>> = { OFFERED: 0, RECONFIRM: 1 }
const submittedCount = computed(() => received.value.filter(a => a.status === 'SUBMITTED').length)
const orderedApplications = computed(() => [...sent.value].sort((a, b) =>
  (responsePriority[applicationState(a)] ?? 2) - (responsePriority[applicationState(b)] ?? 2)))

watch(() => current.value?.postingRevisionId, () => {
  formOpen.value = false
  confirmed.value = false
})

async function showPosting(id: string) {
  if (publicOnly.value) {
    await router.push({ name: 'posting-detail', params: { id }, query: { from: 'recruitment' } })
    return
  }
  lastCard.value = id
  await run(() => open(id))
  await nextTick()
  if (current.value?.postingId === id) postingDetail.value?.focus()
}

async function backToList() {
  if (route.query.posting || route.query.application || route.query.offer) {
    void router.replace({ name: props.mode === 'applied' ? 'applications' : 'recruitment' })
  } else {
    close()
    await nextTick()
    const previous = document.getElementById('open-posting-' + lastCard.value)
    if (previous) previous.focus()
    else filterInput.value?.focus()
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
onMounted(async () => {
  await run(reload)
  if (route.query.offer && application.value) {
    await nextTick()
    applicationHeading.value?.focus()
  }
})
</script>

<template>
  <div v-if="mode === 'browse' || !publicOnly" class="recruitment">
    <RouterLink v-if="detailView" to="/recruitment" class="context-return">
      <ArrowLeft :size="16" aria-hidden="true" />공고 탐색으로 돌아가기
    </RouterLink>
    <header v-if="!current || mode === 'posted'" class="page-head">
      <div>
        <h1>{{ detailView ? '공고 상세' : headings[mode] }}</h1>
        <p v-if="!detailView && publicOnly" class="muted">모집 중인 공고의 예산과 작업 범위를 확인하세요.{{ guest ? ' 지원하려면 로그인이 필요해요.' : '' }}</p>
        <p v-else-if="!detailView && mode === 'browse' && canWrite" class="muted">작업 범위와 마감일을 확인한 뒤 지원서를 작성하세요.</p>
        <p v-else-if="mode === 'applied'" class="muted">제출한 견적과 의뢰인의 질문, 선정 요청을 확인하세요.</p>
        <div v-if="mode === 'posted'" class="actions">
          <RouterLink :to="{ name: 'postings' }" class="text-link">내 공고</RouterLink>
          <RouterLink v-if="current?.status === 'OPEN' && !routesUnavailable" :to="{ name: 'posting-recommendations', params: { id: current.postingId } }" class="text-link">AI 개발자 추천</RouterLink>
        </div>
      </div>
      <div class="actions">
        <RouterLink v-if="mode === 'browse' && !current && !detailView"
          :to="{ name: 'reference-projects' }" class="button-link">과거 사업 참고 사례</RouterLink>
        <button type="button" :disabled="busy" @click="run(reload)">{{ error ? '다시 시도' : '새로고침' }}</button>
      </div>
    </header>
    <p v-if="error" ref="errorNotice" class="error" role="alert" tabindex="-1">{{ error }}
      <RouterLink v-if="failureCode === 'PROFILE_REQUIRED'" to="/profile">개발자 프로필</RouterLink>
      <template v-if="failureCode === 'INVITATION_NOT_PENDING'">
        <RouterLink :to="{ name: 'support-requests' }">받은 지원 요청 확인</RouterLink>
        <button v-if="mayApply && formOpen" type="button" @click="prepareDirectApplication(); setFormOpen(true)">작성한 내용으로 직접 지원 준비</button>
      </template>
    </p>
    <p v-if="message" class="message" role="status">{{ message }}</p>
    <p v-if="busy" role="status" class="muted">{{ publicOnly ? '공고를 불러오는 중…' : '공고와 지원 정보를 확인하는 중…' }}</p>
    <fieldset class="recruitment-content" :disabled="busy" :aria-busy="busy">
      <section v-if="!detailView && !current && mode !== 'posted'" class="recruitment-gallery">
        <template v-if="mode === 'applied'">
          <nav class="section-switch" aria-label="지원 관련 메뉴">
            <RouterLink :to="{ name: 'intake', query: { box: 'received' } }" class="button-link">받은 초대</RouterLink>
            <RouterLink :to="{ name: 'support-requests' }" class="button-link">받은 지원 요청</RouterLink>
          </nav>
          <p v-if="!busy && !error && !sent.length" class="panel empty">제출한 지원서가 없어요.</p>
          <div v-else class="gallery-grid">
            <GalleryCard v-for="a in orderedApplications" :key="a.applicationId" kind="posting" heading="h2"
              :title="postingTitles[a.postingId] ?? '공고 정보를 볼 수 없어요'" :badge="applicationLabels[applicationState(a)] ?? '상태 확인 필요'" :badge-state="applicationState(a)">
              <p class="gallery-meta"><span>{{ applicationRoute(a.route) }}</span><span>{{ money(a.quoteAmountWon) }}</span><span>{{ a.durationDays }}일</span></p>
              <p v-if="a.pendingSelection" class="muted">응답 기한
                <time :datetime="a.pendingSelection.expiresAt">{{ time(a.pendingSelection.expiresAt) }}</time>
              </p>
              <template #actions>
                <RouterLink v-if="a.pendingSelection" class="button-link primary"
                  :to="{ name: 'applications', query: { application: a.applicationId, offer: a.pendingSelection.offerId } }">
                  선정 요청 확인
                </RouterLink>
                <button v-else :id="'open-posting-' + a.postingId" type="button" :class="{ primary: a.status === 'RECONFIRM' && canWrite }" @click="showPosting(a.postingId)">
                  {{ a.status === 'RECONFIRM' ? '변경된 공고 확인' : '지원서 보기' }}
                </button>
              </template>
            </GalleryCard>
          </div>
        </template>
        <template v-else>
          <div class="browse-controls">
            <div v-if="!publicOnly" class="section-switch" role="group" aria-label="모집 상태">
              <button type="button" :aria-pressed="recruitmentStatus === 'OPEN'" @click="run(() => loadBoard('OPEN'))">모집 중</button>
              <button type="button" :aria-pressed="recruitmentStatus === 'ENDED'" @click="run(() => loadBoard('ENDED'))">모집 마감·완료</button>
            </div>
            <label class="sort-control">정렬
              <select :value="sort" @change="run(() => loadBoard(recruitmentStatus, ($event.target as HTMLSelectElement).value as 'LATEST' | 'DEADLINE'))">
                <option value="LATEST">최신 등록순</option>
                <option value="DEADLINE">모집 마감 가까운 순</option>
              </select>
            </label>
          </div>
          <div class="recruitment-search panel" role="search">
            <label for="board-search"><Search aria-hidden="true" :size="18" />공고 제목 검색</label>
            <input id="board-search" ref="filterInput" v-model="search" type="search" maxlength="100"
              placeholder="불러온 공고 제목을 바로 검색하세요" @keydown.esc="clearSearch"
              @keydown.enter.prevent="!$event.isComposing && searchDetails()">
            <button v-if="search.trim()" type="button" @click="searchDetails">본문·요구사항까지 검색</button>
            <button v-if="search" type="button" @click="clearSearch">검색어 지우기</button>
            <strong v-if="!busy && !error" role="status">{{ expandedResults ? '본문·요구사항 포함' : search.trim() ? '제목 검색 결과' : boardCursor ? '불러온 공고' : '전체 공고' }} {{ listings.length }}건</strong>
            <p v-if="searchError" class="error" role="alert">{{ searchError }}</p>
          </div>
          <div v-if="!busy && !error && !listings.length" class="panel empty">
            <p>{{ recruitmentStatus === 'ENDED' ? '볼 수 있는 마감·완료 공고가 없어요.' : publicOnly && !search.trim() ? '아직 모집 중인 공고가 없어요.' : '표시할 공고가 없어요.' }}</p>
            <p v-if="search.trim()" class="muted">{{ !expandedResults && boardCursor ? '전체 공고는 본문·요구사항까지 검색해 보세요.' : '다른 단어로 검색하거나 검색어를 지워 보세요.' }}</p>
          </div>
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
                  <button v-else :id="'open-posting-' + p.postingId" type="button" @click="showPosting(p.postingId)">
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
        <button v-if="!detailView && mode !== 'posted'" class="posting-back" type="button" @click="backToList">
          <ArrowLeft :size="16" aria-hidden="true" />{{ mode === 'applied' ? '지원 목록' : '공고 목록' }}
        </button>
        <div ref="postingDetail" tabindex="-1" role="region" :aria-label="current.title">
          <RecruitmentPosting :posting="current" :labels="labels" :heading="mode === 'posted' ? 'h2' : 'h1'"
            :budget="current.budgetAmountWon == null ? '협의' : money(current.budgetAmountWon)"
            :deadline="time(current.recruitDeadline)">
            <template v-if="showAction" #action>
              <ApplicationMarker v-if="mode === 'browse' && submitted" :status="applicationState(submitted)" />
              <RouterLink v-if="guest" class="button-link primary"
                :to="{ name: 'login', query: { next: '/postings/' + current.postingId + '?from=recruitment' } }">로그인하고 지원하기</RouterLink>
              <RouterLink v-else-if="owner" :to="{ name: 'posting-applicants', params: { id: current.postingId } }" class="button-link">지원자 확인</RouterLink>
              <button v-else-if="mayApply || canRevise" ref="applyButton" class="primary" type="button"
                :aria-expanded="formOpen" aria-controls="recruitment-application-form"
                @click="setFormOpen(!formOpen)">{{ formOpen ? '지원서 접기' : canResubmit ? '지원서 다시 제출' : canRevise ? '지원서 수정' : '지원하기' }}</button>
            </template>
          </RecruitmentPosting>
          <p v-if="mode === 'browse' && !owner && !submitted && !isOpenForRecruitment(current)" class="muted">현재 모집 중이 아니어서 새로 지원할 수 없어요.</p>
          <p v-else-if="routesUnavailable" class="muted">공고 내용을 확인할 수 있지만 지원에 필요한 정보가 부족해 새 지원과 AI 추천은 이용할 수 없어요.</p>
          <PostingReport v-if="mode === 'browse' && !owner && auth.member?.accountType === 'USER'"
            :key="current.postingId + ':' + current.postingRevisionId" :posting-id="current.postingId" :revision-id="current.postingRevisionId" />
        </div>
        <section v-if="mode === 'posted'" class="recruitment-gallery">
          <h2>받은 지원서 <span class="badge">{{ received.length }}건</span></h2>
          <p v-if="received.length !== submittedCount" class="muted">현재 비교 가능한 제안은 {{ submittedCount }}건이에요. 철회하거나 종료된 지원서는 이력으로 남아요.</p>
          <ComparisonPanel v-if="owner && received.length" :key="current.postingRevisionId + ':' + current.rowVersion"
            :posting="current" :applications="received" :can-write="canWrite" @inspect="showApplication" />
          <p v-if="!received.length">아직 지원자가 없어요. 개발자가 지원서를 제출하면 여기에 표시돼요.</p>
          <div v-else class="gallery-grid">
            <GalleryCard v-for="a in received" :key="a.applicationId" kind="developer"
              :title="a.applicantNickname || '지원자'" :badge="applicationLabels[applicationState(a)] ?? '상태 확인 필요'" :badge-state="applicationState(a)">
              <p class="gallery-meta"><span>{{ applicationRoute(a.route) }}</span><span>{{ money(a.quoteAmountWon) }}</span><span>{{ a.durationDays }}일</span></p>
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
        <section v-if="mayApply || canRevise" v-show="formOpen" id="recruitment-application-form" ref="applicationForm"
          class="application-entry" tabindex="-1" aria-label="지원서 작성">
          <p v-if="mayApply && !needsProfile" class="muted">
            {{ !directInstead && !detailView && id(route.query.request) && postingId === current.postingId ? '의뢰인의 지원 요청에 응답하는 지원서예요.' : '이 공고에 직접 지원하는 지원서예요.' }}
          </p>
          <div v-if="needsProfile" class="panel fields">
            <p>지원서를 보내려면 먼저 개발자 프로필을 작성해 주세요.</p>
            <RouterLink :to="{ name: 'profile' }" class="button-link primary">개발자 프로필 작성</RouterLink>
          </div>
          <RecruitmentApplicationForm v-else v-model="form" v-model:answers="answers" v-model:confirmed="confirmed"
            :items="current.items" :requires-confirmation="canRevise" :reconfirming="canResubmit"
            @submit="submitApplication(current)" @close="setFormOpen(false)" />
        </section>
        <section v-if="!publicOnly && application" class="account-panel submitted-application">
          <h2 ref="applicationHeading" tabindex="-1">
            {{ owner ? application.profileSnapshot?.headline || '지원자' : '내 지원서' }}
          </h2>
          <ApplicationMarker v-if="!owner" :status="offer?.status === 'PENDING' ? 'OFFERED' : applicationState(application)" />
          <dl class="facts">
            <div><dt>지원 경로</dt><dd>{{ applicationRoute(application.route) }}</dd></div>
            <div><dt>제안 금액</dt><dd>{{ money(application.quoteAmountWon) }}</dd></div>
            <div><dt>예상 기간</dt><dd>{{ application.durationDays }}일</dd></div>
            <div><dt>착수 가능일</dt><dd>{{ application.availableStartDate ?? '협의' }}</dd></div>
          </dl>
          <RouterLink :to="{ name: 'application-history', params: { applicationId: application.applicationId } }"
            class="text-link">지원서 제출 이력</RouterLink>
          <button v-if="canWithdraw" type="button" class="danger-outline" @click="openWithdrawal">지원 철회</button>
          <RouterLink v-if="owner" :to="portfolio(application)" class="text-link">프로필·프로젝트</RouterLink>
          <PublicFeedback v-if="owner" :key="application.applicantId" :member="application.applicantId" label="공개 후기" />
          <div class="form-grid">
            <div><h3>작업 계획</h3><p>{{ application.workPlan }}</p></div>
            <div><h3>추가 비용</h3><p>{{ application.additionalCosts || '없음' }}</p></div>
          </div>
          <div v-if="application.answers.length" class="submitted-scope">
            <article v-for="a in application.answers" :key="a.itemId">
              <span class="badge" :class="{ discuss: a.state === 'DISCUSS' }">{{ labels[a.state] ?? '확인 필요' }}</span>
              <h3>{{ title(a.itemId) }}</h3>
              <p v-if="a.text">{{ a.text }}</p>
            </article>
          </div>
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
            <div v-if="t.latestReply" class="fields">
              <div><strong>개발자 답변</strong><p class="preserve">{{ t.latestReply.answer }}</p></div>
              <div><strong>계약에 제안한 조건</strong><p class="preserve">{{ t.latestReply.proposedTerm }}</p></div>
              <p>추가 금액 {{ money(t.latestReply.additionalAmountWon) }} · 추가 기간 {{ t.latestReply.additionalDays }}일</p>
              <small>제안한 조건은 계약 협의에서 양쪽이 확인한 뒤 확정할 수 있어요.</small>
            </div>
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
          <div v-if="unresolved.length && application.status === 'SUBMITTED' && !offer?.workspaceId">
            <p>{{ owner ? '선정 요청을 보내려면 아래 항목에 대해 지원자에게 질문하고 답변을 받아 주세요.' : '아래 항목은 작업 범위를 더 정해야 해요. 의뢰인이 보낸 질문이 있으면 답변해 주세요.' }}</p>
            <ul><li v-for="item in unresolved" :key="item.itemId">{{ item.title }}</li></ul>
          </div>
          <details v-if="owner && application.postingRevisionId === current.postingRevisionId && (!offer?.workspaceId || offer.basisCurrent) && ['SUBMITTED','ACCEPTED'].includes(application.status)" class="question-form">
            <summary>지원자에게 질문하기</summary>
          <form @submit.prevent="ask(application)">
            <label>질문할 항목<select v-model="itemId" required><option value="">선택</option>
              <option v-for="item in current.items" :key="item.itemId" :value="item.itemId">{{ item.title }}</option>
            </select></label>
            <label>지원자에게 확인할 내용<textarea v-model.trim="question" required maxlength="4000"></textarea></label>
            <button class="button">질문 보내기</button>
          </form>
          </details>
          <section v-if="historicalOffer" aria-label="이전 선정 요청">
            <p>이전 선정 요청 {{ labels[historicalOffer.status] ?? '상태 확인 필요' }}</p>
            <p class="muted">응답 기한 {{ time(historicalOffer.expiresAt) }}</p>
            <button class="button" type="button" @click="showApplication(application.applicationId)">현재 선정 상태 보기</button>
          </section>
          <template v-else>
            <p v-if="offer">선정 요청 {{ labels[offer.status] ?? '상태 확인 필요' }} / 응답 기한 {{ time(offer.expiresAt) }}</p>
            <p v-if="offer?.workspaceId && application.status === 'CLOSED'">협의 종료</p>
            <RouterLink v-else-if="offer?.workspaceId" class="button-link primary" :to="{ name: 'selected-contract', params: { id: application.applicationId }, query: { workspace: offer.workspaceId } }">계약 협의 열기</RouterLink>
            <template v-else-if="offer?.status === 'PENDING'">
              <button v-if="owner" class="button" @click="decide(offer,'cancel')">선정 요청 취소</button>
              <template v-else>
                <button class="button primary" :disabled="!canWrite || !offer.basisCurrent || offer.currentApplicationVersion !== application.rowVersion" @click="decide(offer,'accept')">선정 수락하고 계약 협의 시작</button>
                <button class="button" @click="decide(offer,'decline')">선정 거절</button>
              </template>
            </template>
            <form v-else-if="mode === 'posted' && canWrite && ['OPEN','EXPIRED'].includes(current.status) && application.status === 'SUBMITTED' && application.postingRevisionId === current.postingRevisionId" class="selection-action" @submit.prevent="select(application,current)">
              <div><h3>이 개발자에게 맡기기</h3><p class="muted">개발자가 요청을 수락하면 모집이 완료되고 계약 협의가 열려요.</p></div>
              <label>선정 응답 기한 (현지 시각)<input v-model="expires" type="datetime-local" required></label>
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
.sort-control { min-width: 0; max-width: 100%; margin-inline-start: auto; }
.load-more { display: flex; justify-content: center; margin: 16px 0; }
.recruitment-gallery { display: grid; gap: 14px; margin-bottom: 18px; }
.recruitment .recruitment-search { display: flex; align-items: center; flex-wrap: wrap; gap: 12px; padding: 16px 20px; margin: 0; }
.recruitment .recruitment-search label { display: flex; flex-direction: row; align-items: center; }
.recruitment-search svg, .recruitment-search strong { color: var(--blue-dark); }
.recruitment-search input { flex: 1 1 280px; }
.recruitment-search strong { margin-inline-start: auto; font-size: 14px; }
.recruitment-gallery :deep(.gallery-card-actions > span:first-child) { margin-right: auto; }
.recruitment .submitted-application { width: 100%; }
.submitted-application h3 { font-size: 16px; }
.submitted-application .form-grid > div { display: grid; align-content: start; gap: 8px; }
.submitted-scope { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%,260px), 1fr)); gap: 12px; }
.submitted-scope article { padding: 16px; background: var(--soft); border-radius: 10px; display: grid; align-content: start; gap: 9px; }
.submitted-scope .badge { color: var(--blue-dark); background: white; }
.submitted-scope .discuss { color: #76420d; background: #fff1d6; }
@media (max-width: 620px) {
  .recruitment-search input { flex-basis: 100%; }
  .recruitment .recruitment-search { padding: 14px; gap: 8px; }
}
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

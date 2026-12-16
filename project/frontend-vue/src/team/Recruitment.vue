<script setup lang="ts">
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import { ArrowLeft, Search } from 'lucide-vue-next'
import { useRoute, useRouter } from 'vue-router'
import { isOpenForRecruitment } from './access'
import GalleryCard from './GalleryCard.vue'
import ComparisonPanel from './ComparisonPanel.vue'
import PublicFeedback from './PublicFeedback.vue'
import RecruitmentApplicationForm from './RecruitmentApplicationForm.vue'
import RecruitmentPosting from './RecruitmentPosting.vue'
import type { Posting } from './recruitment'
import { useRecruitment, type RecruitmentMode } from './useRecruitment'

const props = defineProps<{ mode: RecruitmentMode; detailId?: string }>()
const route = useRoute()
const router = useRouter()
const id = (value: unknown) => typeof value === 'string' && /^[1-9][0-9]{0,18}$/.test(value) ? value : undefined
const postingId = id(props.detailId ?? (props.mode === 'posted' ? route.params.id : route.query.posting))
const headings: Record<RecruitmentMode, string> = { browse: '공고 탐색', applied: '내 지원', posted: '지원자 확인' }
const {
  guest, publicOnly, expandedResults, searchError, searchDetails,
  application, offer, current, owner, submitted, canWrite, received, busy, message, error, search, listings, unresolved,
  expires, question, itemId, reply, answers, form, labels, time, money, title, sent, postingTitles, questions,
  run, reload, inspect, open, close, apply, select, decide, ask, answer,
} = useRecruitment(props.mode, {
  postingId,
  applicationId: id(route.query.application),
  invitationId: props.detailId ? undefined : id(route.query.request),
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
const canApply = computed(() => props.mode === 'browse' && current.value
  && !owner.value && canWrite.value && !submitted.value && isOpenForRecruitment(current.value))
const showAction = computed(() => {
  if (props.mode === 'posted' || !current.value) return false
  if (publicOnly.value) return guest.value && isOpenForRecruitment(current.value)
  return owner.value || canApply.value
})

watch(() => current.value?.postingRevisionId, () => { formOpen.value = false })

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
  if (route.query.posting || route.query.application) {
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
  await apply(posting)
  if (error.value) {
    await nextTick()
    errorNotice.value?.focus()
    return
  }
  if (application.value?.postingId !== posting.postingId) return
  formOpen.value = false
  await nextTick()
  applicationHeading.value?.focus()
}

async function showApplication(id: string) {
  await run(() => inspect(id))
  if (error.value || application.value?.applicationId !== id) return
  await nextTick()
  applicationHeading.value?.focus()
}
onMounted(() => run(reload))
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
        <p v-else-if="!detailView && mode === 'browse'" class="muted">작업 범위와 마감일을 확인한 뒤 지원서를 작성하세요.</p>
        <p v-else-if="mode === 'applied'" class="muted">제출한 견적과 의뢰인의 질문, 선정 요청을 확인하세요.</p>
        <div v-if="mode === 'posted'" class="actions">
          <RouterLink :to="{ name: 'postings' }" class="text-link">내 공고</RouterLink>
          <RouterLink v-if="current?.status === 'OPEN'" :to="{ name: 'posting-recommendations', params: { id: current.postingId } }" class="text-link">AI 개발자 추천</RouterLink>
        </div>
      </div>
      <button type="button" :disabled="busy" @click="run(reload)">{{ error ? '다시 시도' : '새로고침' }}</button>
    </header>
    <p v-if="error" ref="errorNotice" class="error" role="alert" tabindex="-1">{{ error }} <RouterLink v-if="!publicOnly && mode !== 'posted'" to="/profile">개발자 프로필</RouterLink></p>
    <p v-if="message" class="message" role="status">{{ message }}</p>
    <p v-if="busy" role="status" class="muted">{{ publicOnly ? '공고를 불러오는 중…' : '공고와 지원 정보를 확인하는 중…' }}</p>
    <fieldset class="recruitment-content" :disabled="busy" :aria-busy="busy">
      <section v-if="!detailView && !current && mode !== 'posted'" class="recruitment-gallery">
        <template v-if="mode === 'applied'">
          <p v-if="!busy && !error && !sent.length" class="panel empty">제출한 지원서가 없어요.</p>
          <div v-else class="gallery-grid">
            <GalleryCard v-for="a in sent" :key="a.applicationId" kind="posting" heading="h2"
              :title="postingTitles[a.postingId] ?? '공고 #' + a.postingId" :badge="labels[a.status] ?? a.status">
              <p class="gallery-meta"><span>{{ money(a.quoteAmountWon) }}</span><span>{{ a.durationDays }}일</span></p>
              <template #actions>
                <span class="muted" :id="'application-number-' + a.applicationId">지원서 #{{ a.applicationId }}</span>
                <button type="button" :id="'open-posting-' + a.postingId" :aria-describedby="'application-number-' + a.applicationId" @click="showPosting(a.postingId)">지원서 보기</button>
              </template>
            </GalleryCard>
          </div>
        </template>
        <template v-else>
          <div class="recruitment-search panel" role="search">
            <label for="board-search"><Search aria-hidden="true" :size="18" />공고 제목 검색</label>
            <input id="board-search" ref="filterInput" v-model="search" type="search" maxlength="100"
              placeholder="공고 제목의 일부를 입력하세요" @keydown.esc="clearSearch"
              @keydown.enter.prevent="!$event.isComposing && searchDetails()">
            <button v-if="search.trim()" type="button" @click="searchDetails">본문·요구사항까지 검색</button>
            <button v-if="search" type="button" @click="clearSearch">검색어 지우기</button>
            <strong v-if="!busy && !error" role="status">{{ expandedResults ? '본문·요구사항 포함' : search.trim() ? '검색 결과' : '전체 공고' }} {{ listings.length }}건</strong>
            <p v-if="searchError" class="error" role="alert">{{ searchError }}</p>
          </div>
          <div v-if="!busy && !error && !listings.length" class="panel empty">
            <p>{{ publicOnly && !search.trim() ? '아직 모집 중인 공고가 없어요.' : '표시할 공고가 없어요.' }}</p>
            <p v-if="search.trim()" class="muted">다른 단어로 검색하거나 검색어를 지워 보세요.</p>
          </div>
          <div v-else class="gallery-grid">
            <GalleryCard v-for="p in listings" :key="p.postingId" kind="posting" heading="h2"
              :title="p.title" :badge="labels[p.status] ?? p.status">
              <p class="gallery-meta">
                <span>{{ p.budgetAmountWon == null ? '예산 협의' : money(p.budgetAmountWon) }}</span>
                <span v-if="p.recruitDeadline"><time :datetime="p.recruitDeadline">{{ time(p.recruitDeadline) }}</time> 마감</span>
              </p>
              <template #actions>
                <span :id="'board-entry-' + p.postingId" class="muted">공고 #{{ p.postingId }}</span>
                <button :id="'open-posting-' + p.postingId" type="button" :aria-describedby="'board-entry-' + p.postingId" @click="showPosting(p.postingId)">공고 보기</button>
              </template>
            </GalleryCard>
          </div>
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
              <RouterLink v-if="guest" class="button-link primary"
                :to="{ name: 'login', query: { next: '/postings/' + current.postingId + '?from=recruitment' } }">로그인하고 지원하기</RouterLink>
              <RouterLink v-else-if="owner" :to="{ name: 'posting-applicants', params: { id: current.postingId } }" class="button-link">지원자 확인</RouterLink>
              <button v-else ref="applyButton" class="primary" type="button"
                :aria-expanded="formOpen" aria-controls="recruitment-application-form"
                @click="setFormOpen(!formOpen)">{{ formOpen ? '지원서 접기' : '지원하기' }}</button>
            </template>
          </RecruitmentPosting>
        </div>
        <section v-if="mode === 'posted'" class="recruitment-gallery">
          <h2>받은 지원서</h2>
          <ComparisonPanel v-if="owner && received.length" :key="current.postingRevisionId + ':' + current.rowVersion"
            :posting="current" :applications="received" @inspect="showApplication" />
          <p v-if="!received.length">아직 지원자가 없어요.</p>
          <div v-else class="gallery-grid">
            <GalleryCard v-for="a in received" :key="a.applicationId" kind="developer"
              :title="'개발자 #' + a.applicantId" :badge="labels[a.status] ?? a.status">
              <p class="gallery-meta"><span>{{ money(a.quoteAmountWon) }}</span><span>{{ a.durationDays }}일</span></p>
              <template #actions>
                <button type="button" :class="{ 'active-application': application?.applicationId === a.applicationId }"
                  @click="showApplication(a.applicationId)">지원서 보기</button>
                <RouterLink :to="portfolio(a)" class="text-link">프로필·프로젝트</RouterLink>
              </template>
            </GalleryCard>
          </div>
        </section>
        <section v-if="canApply" v-show="formOpen" id="recruitment-application-form" ref="applicationForm"
          class="application-entry" tabindex="-1" aria-label="지원서 작성">
          <RecruitmentApplicationForm v-model="form" v-model:answers="answers" :items="current.items"
            @submit="submitApplication(current)" @close="setFormOpen(false)" />
        </section>
        <section v-if="!publicOnly && application" class="account-panel submitted-application">
          <h2 ref="applicationHeading" tabindex="-1">
            {{ owner ? application.profileSnapshot?.headline || '개발자 #' + application.applicantId : '내 지원서' }}
          </h2>
          <p class="gallery-meta"><span>{{ money(application.quoteAmountWon) }}</span><span>{{ application.durationDays }}일</span></p>
          <RouterLink v-if="owner" :to="portfolio(application)" class="text-link">프로필·프로젝트</RouterLink>
          <PublicFeedback v-if="owner" :key="application.applicantId" :member="application.applicantId" label="공개 후기" />
          <p>착수 가능일 {{ application.availableStartDate ?? '협의' }}</p>
          <div class="form-grid">
            <div><h3>작업 계획</h3><p>{{ application.workPlan }}</p></div>
            <div><h3>추가 비용</h3><p>{{ application.additionalCosts }}</p></div>
          </div>
          <div v-if="application.answers.length" class="submitted-scope">
            <article v-for="a in application.answers" :key="a.itemId">
              <span class="badge" :class="{ discuss: a.state === 'DISCUSS' }">{{ labels[a.state] ?? a.state }}</span>
              <h3>{{ title(a.itemId) }}</h3>
              <p v-if="a.text">{{ a.text }}</p>
            </article>
          </div>
          <p v-if="application.postingRevisionId !== current.postingRevisionId">이전 공고에 제출된 지원서예요.</p>
          <article v-for="t in questions" :key="t.threadId" class="clarification">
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
          <RouterLink v-else-if="offer?.workspaceId" class="button-link primary" :to="{ name: 'selected-contract', params: { id: application.applicationId } }">계약 협의 열기</RouterLink>
          <template v-else-if="offer?.status === 'PENDING'">
            <button v-if="owner" class="button" @click="decide(offer,'cancel')">선정 요청 취소</button>
            <template v-else>
              <button class="button primary" :disabled="!canWrite || !offer.basisCurrent || offer.currentApplicationVersion !== application.rowVersion" @click="decide(offer,'accept')">선정 수락하고 계약 협의 시작</button>
              <button class="button" @click="decide(offer,'decline')">선정 거절</button>
            </template>
          </template>
          <form v-else-if="mode === 'posted' && canWrite && ['OPEN','EXPIRED'].includes(current.status) && application.status === 'SUBMITTED' && application.postingRevisionId === current.postingRevisionId" @submit.prevent="select(application,current)">
            <label>선정 응답 기한 (현지 시각)<input v-model="expires" type="datetime-local" required></label>
            <button class="button primary" :disabled="!!unresolved.length">선정 요청 보내기</button>
          </form>
        </section>
      </template>
    </fieldset>
  </div>
</template>

<style scoped>
.recruitment { overflow-wrap: anywhere; }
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
.posting-back:hover { color: #2456d8; }
.application-entry { scroll-margin-top: 16px; }
.account-panel { width: min(100%, 760px); }
.account-panel p { white-space: pre-wrap; }
.clarification { padding-block: 1rem; border-top: 1px solid var(--border); }
.active-application { background: #eaf0ff; border-color: #b8c8ef; }
</style>

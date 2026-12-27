<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { ArrowRight, ChevronRight, ClipboardCheck, FilePenLine, MessagesSquare, RefreshCw, Search } from 'lucide-vue-next'
import homeArt from '../../review/assets/home.webp'
import { useAuthStore } from '../auth-store'
import { canStartTrade, isOpenForRecruitment } from '../access'
import { publicGet } from '../session-api-client'
import { won } from '../contract-format'
import type { Page } from '../policy-api'
import type { Listing } from '../recruitment'
import '../public-home.css'

const auth = useAuthStore()
const listings = ref<Listing[]>([])
const loading = ref(false)
const failed = ref(false)
const deadline = new Intl.DateTimeFormat('ko-KR', {
  dateStyle: 'medium', timeStyle: 'short', timeZone: 'Asia/Seoul',
})
async function loadListings() {
  if (loading.value) return
  loading.value = true
  failed.value = false
  try {
    const page = await publicGet<Page<Listing>>('/postings?limit=3')
    listings.value = page.items.filter(isOpenForRecruitment).slice(0, 3)
  } catch {
    failed.value = true
  } finally {
    loading.value = false
  }
}
onMounted(loadListings)
</script>

<template>
  <div class="public-home">
    <section class="welcome" aria-labelledby="welcome-title">
      <div class="welcome-copy">
        <p class="welcome-kicker">소상공인과 개발자를 위한 웹 외주</p>
        <h1 id="welcome-title">우리 가게 웹사이트, <span>의뢰부터 검수까지</span></h1>
        <p class="welcome-message">필요한 기능을 적고 개발자의 제안을 비교해 보세요. 완성된 웹사이트를 받을 때는 계약한 내용을 하나씩 확인할 수 있어요.</p>
        <div class="welcome-actions">
          <RouterLink v-if="!auth.member || canStartTrade(auth.member)" to="/intake" class="button primary">
            의뢰 시작하기 <ArrowRight :size="18" aria-hidden="true"/>
          </RouterLink>
          <RouterLink to="/recruitment" class="button outline"><Search :size="17" aria-hidden="true"/>공고 둘러보기</RouterLink>
        </div>
        <p v-if="!auth.member" class="welcome-note">공고는 바로 볼 수 있어요. 의뢰와 지원은 로그인 후 가능해요.</p>
        <RouterLink v-else-if="auth.member.accountType === 'USER'" to="/home" class="welcome-return">
          내 작업 이어가기 <ChevronRight :size="17" aria-hidden="true"/>
        </RouterLink>
      </div>
      <img :src="homeArt" width="1536" height="1024" alt="레스토랑에서 노트북을 확인하는 사장님" fetchpriority="high">
    </section>

    <section aria-labelledby="recruiting-title">
      <div class="recruiting-head">
        <h2 id="recruiting-title">모집 중인 공고</h2>
        <RouterLink to="/recruitment">전체 보기 <ChevronRight :size="17" aria-hidden="true"/></RouterLink>
      </div>
      <div v-if="loading" class="listing-state" role="status">공고를 확인하고 있어요.</div>
      <div v-else-if="failed" class="listing-state">
        <p role="alert">공고를 불러오지 못했습니다.</p>
        <button type="button" @click="loadListings"><RefreshCw :size="16" aria-hidden="true"/>다시 불러오기</button>
      </div>
      <p v-else-if="!listings.length" class="listing-state" role="status">지금 모집 중인 공고가 없습니다.</p>
      <ul v-else class="new-listings">
        <li v-for="posting in listings" :key="posting.postingId">
          <RouterLink class="listing-link" :to="{ path: '/postings/' + posting.postingId, query: { from: 'recruitment' } }">
            <h3>{{ posting.title }}</h3>
            <p class="listing-close">모집 마감 <time :datetime="posting.recruitDeadline">{{ deadline.format(new Date(posting.recruitDeadline)) }}</time></p>
            <div class="listing-budget">
              <span>예산 <strong>{{ posting.budgetAmountWon == null ? '협의' : won(posting.budgetAmountWon) }}</strong></span>
              <ArrowRight :size="19" aria-hidden="true"/>
            </div>
          </RouterLink>
        </li>
      </ul>
    </section>

    <section id="guide" tabindex="-1" aria-labelledby="guide-title">
      <h2 id="guide-title">딸깍 이용 안내</h2>
      <div class="role-guide">
        <article>
          <h3><MessagesSquare :size="22" aria-hidden="true"/>웹사이트를 맡기려면</h3>
          <p>원하는 기능을 적고 초안을 저장하세요. 필요한 경우 AI 상담으로 내용을 정리할 수 있어요. 의뢰서가 준비되면 공고를 올리거나 개발자를 직접 초대하세요.</p>
        </article>
        <article>
          <h3><FilePenLine :size="22" aria-hidden="true"/>개발자로 참여하려면</h3>
          <p>공고에서 필요한 기능과 모집 마감일을 확인하세요. 로그인 후 구현할 기능과 견적, 작업 기간을 제안하세요.</p>
        </article>
        <article>
          <h3><ClipboardCheck :size="22" aria-hidden="true"/>계약하고 검수할 때는</h3>
          <p>의뢰인과 개발자가 작업 범위와 금액에 동의하면 계약이 확정돼요. 추가 요청은 따로 협의하고, 납품 후에는 마지막으로 합의한 계약에 맞게 완성됐는지 확인하세요.</p>
        </article>
      </div>
    </section>
  </div>
</template>

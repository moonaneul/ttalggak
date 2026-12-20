<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { ArrowLeft, ExternalLink, Search } from 'lucide-vue-next'
import { useRoute, useRouter } from 'vue-router'
import GalleryCard from '../GalleryCard.vue'
import { referenceProject, referenceProjects, type ReferenceProject } from '../reference-api'
import { ApiError } from '../session-api-client'

const props = defineProps<{ id?: string }>()
const route = useRoute()
const router = useRouter()
const rows = ref<ReferenceProject[]>([])
const detail = ref<ReferenceProject | null>(null)
const appliedKeyword = typeof route.query.q === 'string' ? Array.from(route.query.q.trim()).slice(0, 100).join('') : ''
const keyword = ref(appliedKeyword)
const cursor = ref<string | null>(null)
const busy = ref(false)
const error = ref('')
const retryMore = ref(false)
const moneyFormat = new Intl.NumberFormat('ko-KR')
const taxLabels = { INCLUDED: '부가세 포함', EXCLUDED: '부가세 별도', UNKNOWN: '부가세 여부 미확인' }
const basisLabels = { CONTRACT_DATE: '계약일 기준', START_NOTICE: '착수 통보 기준', FIXED_DATE: '지정일 기준', UNKNOWN: '시작 기준 미확인' }
function money(amount?: string | null) {
  if (typeof amount !== 'string' || !/^(0|[1-9][0-9]{0,18})$/.test(amount)) return '미확인'
  const won = BigInt(amount)
  return won <= 9223372036854775807n ? moneyFormat.format(won) + '원' : '미확인'
}
const period = (days: number | null) => days && days > 0 ? days + '일' : '기간 미확인'
function periodBasis(row: ReferenceProject) {
  if (row.periodStartBasis === 'UNKNOWN' && row.periodStartDetail === 'START_DATE'
      && row.periodDays && row.periodDays > 0 && row.locator?.includes('착수일부터')) return '착수일 기준'
  return basisLabels[row.periodStartBasis ?? 'UNKNOWN'] ?? basisLabels.UNKNOWN
}
// A withheld financial section has no public values. UNKNOWN is an explicit
// tax status and a published zero amount is a valid figure.
function hasPricing(row: ReferenceProject) {
  return row.budgetAmountWon != null || row.taxTreatment != null || row.contractTotalWon != null
}
// The catalog's tax treatment belongs to the notice budget only.
function budgetTax(row: ReferenceProject) {
  return row.budgetAmountWon != null || row.contractTotalWon == null
    ? taxLabels[row.taxTreatment ?? 'UNKNOWN'] : ''
}
const listQuery = (term: string) => term ? { q: term } : {}

function search() {
  const term = keyword.value.trim()
  if (term === appliedKeyword) return load()
  return router.replace({ name: 'reference-projects', query: listQuery(term) })
}

async function load(more = false) {
  if (busy.value || (more && cursor.value === null)) return
  busy.value = true
  error.value = ''
  retryMore.value = more
  if (!more) {
    rows.value = []
    detail.value = null
    cursor.value = null
  }
  try {
    if (props.id) {
      detail.value = await referenceProject(props.id)
      return
    }
    const page = await referenceProjects(appliedKeyword, more ? cursor.value ?? undefined : undefined)
    rows.value = more ? [...rows.value, ...page.items] : page.items
    cursor.value = page.nextCursor
  } catch (cause) {
    if (cause instanceof ApiError && cause.status === 404 && props.id) {
      error.value = '이 참고 사례를 열 수 없어요.'
    } else if (cause instanceof ApiError && [404, 503].includes(cause.status)) {
      error.value = '이 서버에서 참고 사례를 아직 볼 수 없어요.'
    } else {
      error.value = '참고 사례를 불러오지 못했어요. 다시 시도해 주세요.'
    }
  } finally {
    busy.value = false
  }
}
onMounted(load)
</script>

<template>
  <div v-if="id" class="reference-detail">
    <RouterLink :to="{ name: 'reference-projects', query: listQuery(appliedKeyword) }" class="button-link">
      <ArrowLeft :size="16" aria-hidden="true" /> 참고 사례 목록
    </RouterLink>
    <article v-if="detail" class="panel">
      <p class="muted">과거 사업 참고 사례</p>
      <h1>{{ detail.title }}</h1>
      <dl class="reference-facts">
        <div v-if="detail.agencyName"><dt>기관</dt><dd>{{ detail.agencyName }}</dd></div>
        <div v-if="detail.noticeNumber"><dt>공고 번호</dt><dd>{{ detail.noticeNumber }}</dd></div>
        <div v-if="hasPricing(detail)">
          <dt>공고 예산</dt>
          <dd>{{ detail.budgetAmountWon == null ? '예산 미확인' : money(detail.budgetAmountWon) }}</dd>
          <dd v-if="budgetTax(detail)">{{ budgetTax(detail) }}</dd>
        </div>
        <div v-if="hasPricing(detail)">
          <dt>계약 총액</dt>
          <dd>{{ money(detail.contractTotalWon) }}</dd>
          <dd v-if="detail.contractTotalWon != null">{{ taxLabels.UNKNOWN }}</dd>
        </div>
        <div>
          <dt>기간</dt>
          <dd>{{ period(detail.periodDays) }}</dd>
          <dd>{{ periodBasis(detail) }}</dd>
        </div>
        <div v-if="detail.actualStartDate"><dt>시작일</dt><dd><time :datetime="detail.actualStartDate">{{ detail.actualStartDate }}</time></dd></div>
        <div v-if="detail.actualEndDate"><dt>종료일</dt><dd><time :datetime="detail.actualEndDate">{{ detail.actualEndDate }}</time></dd></div>
        <div class="reference-source">
          <dt>출처</dt>
          <dd><a :href="detail.sourceUrl" class="text-link" target="_blank" rel="noopener noreferrer">{{ detail.sourceName }} <ExternalLink :size="14" aria-hidden="true" /></a></dd>
          <dd>{{ detail.locator }}</dd>
        </div>
      </dl>
    </article>
  </div>
  <template v-else>
    <header class="page-head">
      <h1>과거 사업 참고 사례</h1>
    </header>
    <form class="reference-search fields" role="search" @submit.prevent="search">
      <label for="reference-search">사업명 검색</label>
      <div class="actions">
        <input id="reference-search" v-model="keyword" type="search" maxlength="100" placeholder="예: 홈페이지 구축">
        <button type="submit" :disabled="busy"><Search :size="16" aria-hidden="true" /> 검색</button>
      </div>
    </form>
    <div v-if="rows.length" class="gallery-grid">
      <GalleryCard v-for="row in rows" :key="row.referenceProjectId" kind="project" heading="h2"
        :title="row.title" badge="참고 사례">
        <p>{{ row.agencyName || row.sourceName }}</p>
        <p class="gallery-meta reference-terms">
          <template v-if="hasPricing(row)">
            <span>공고 예산 {{ row.budgetAmountWon == null ? '예산 미확인' : money(row.budgetAmountWon) }}<template v-if="budgetTax(row)"> · {{ budgetTax(row) }}</template></span>
            <span>계약 총액 {{ money(row.contractTotalWon) }}<template v-if="row.contractTotalWon != null"> · {{ taxLabels.UNKNOWN }}</template></span>
          </template>
          <span>{{ period(row.periodDays) }} · {{ periodBasis(row) }}</span>
        </p>
        <template #actions>
          <RouterLink :to="{ name: 'reference-project', params: { id: row.referenceProjectId }, query: listQuery(appliedKeyword) }"
            class="button-link">사례 보기</RouterLink>
        </template>
      </GalleryCard>
    </div>
    <p v-else-if="!busy && !error && !cursor" class="panel">{{ appliedKeyword ? '검색 조건에 맞는 참고 사례가 없어요.' : '공개된 참고 사례가 없어요.' }}</p>
    <button v-if="cursor" type="button" class="more" :disabled="busy" @click="load(true)">더 보기</button>
  </template>
  <p v-if="busy" role="status" class="muted">참고 사례를 불러오는 중…</p>
  <div v-if="error" class="error">
    <p role="alert">{{ error }}</p>
    <button type="button" @click="load(retryMore)">다시 시도</button>
  </div>
</template>

<style scoped>
.reference-search { max-width: 420px; margin-bottom: 20px; }
.reference-search .actions { display: grid; grid-template-columns: minmax(0, 1fr) auto; margin-top: 0; }
.reference-search button { display: inline-flex; align-items: center; gap: 5px; }
.reference-terms { display: grid; gap: 6px; line-height: 1.5; }
.reference-detail { display: grid; grid-template-columns: minmax(0, 1fr); justify-items: start; gap: 20px; overflow-wrap: anywhere; }
.reference-detail article { width: min(100%, 960px); }
.reference-detail article h1 { margin: 6px 0 22px; font-size: clamp(24px,3vw,34px); }
.reference-facts { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 180px), 1fr)); gap: 12px; margin: 0; }
.reference-facts > div { padding: 15px; background: var(--soft); border-radius: 10px; }
.reference-facts > .reference-source { grid-column: 1 / -1; background: var(--paper); border: 1px solid var(--border); }
.reference-facts dt { font-weight: 650; font-size: 13px; color: var(--muted); }
.reference-facts dd { margin: 5px 0 0; line-height: 1.5; }
.more { margin-top: 18px; }
</style>

<script setup lang="ts">
import { nextTick, onMounted, ref } from 'vue'
import { ArrowRight, ChevronDown, Search, UsersRound } from 'lucide-vue-next'
import { useRoute, useRouter } from 'vue-router'
import { canStartTrade } from '../access'
import { useAuthStore } from '../auth-store'
import GalleryCard from '../GalleryCard.vue'
import { ApiError, developerDirectory, type DeveloperDirectoryEntry } from '../change-api'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const query = typeof route.query.q === 'string' ? route.query.q.slice(0, 100).trim() : ''
const search = ref(query)
const grid = ref<HTMLElement>()
const rows = ref<DeveloperDirectoryEntry[]>([])
const cursor = ref<string | null>(null)
const busy = ref(true)
const error = ref('')

async function load(more = false) {
  if (more && (busy.value || !cursor.value)) return
  const previous = rows.value.length
  busy.value = true
  error.value = ''
  try {
    const page = await developerDirectory(query, more ? cursor.value ?? undefined : undefined)
    rows.value = more ? [...rows.value, ...page.items] : page.items
    cursor.value = page.nextCursor
    if (more && page.items.length) {
      await nextTick()
      const first = grid.value?.children[previous]
      first?.querySelector<HTMLElement>('a')?.focus({ preventScroll: true })
      first?.scrollIntoView({
        block: 'center',
        behavior: window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'instant' : 'smooth',
      })
    }
  } catch (cause) {
    error.value = cause instanceof ApiError && cause.status === 404
      ? '현재 서버에서 개발자 목록을 제공하지 않아요.'
      : '개발자 목록을 불러오지 못했어요.'
  } finally {
    busy.value = false
  }
}

function submit() {
  const q = search.value.trim()
  if (q === query) void load()
  else void router.replace({ name: 'developer-directory', query: { q: q || undefined } })
}

onMounted(load)
</script>

<template>
  <header class="page-head"><h1>개발자 탐색</h1></header>
  <form class="directory-search" role="search" @submit.prevent="submit">
    <label>개발자 검색<input v-model="search" type="search" maxlength="100" placeholder="닉네임, 개발 분야, 기술"></label>
    <button class="primary" type="submit" :disabled="busy"><Search :size="16" aria-hidden="true" /> 검색</button>
  </form>
  <p v-if="busy && !rows.length" role="status" class="muted">개발자를 불러오는 중…</p>
  <div v-if="error" class="error">
    <p role="alert">{{ error }}</p>
    <button type="button" :disabled="busy" @click="load(rows.length > 0)">다시 불러오기</button>
  </div>
  <section v-if="!busy && !error && !rows.length" class="panel empty">
    <UsersRound :size="28" aria-hidden="true" />
    <h2>{{ query ? '검색 조건에 맞는 개발자가 없어요' : '공개된 개발자 프로필이 없어요' }}</h2>
    <RouterLink v-if="query" :to="{ name: 'developer-directory' }" class="button-link">전체 개발자 보기</RouterLink>
  </section>
  <div v-if="rows.length" ref="grid" class="gallery-grid directory-grid">
    <GalleryCard v-for="row in rows" :key="row.memberId" kind="developer" heading="h2" :title="row.nickname"
      :badge="row.availableForNewWork ? '새 작업 가능' : undefined" badge-state="OPEN">
      <p class="directory-headline">{{ row.headline }}</p>
      <p class="gallery-meta">{{ row.field }} <span>프로젝트 {{ row.experienceCount }}개</span></p>
      <ul v-if="row.skills.length" class="gallery-tags" aria-label="보유 기술">
        <li v-for="skill in row.skills" :key="skill" class="badge">{{ skill }}</li>
      </ul>
      <template #actions>
        <RouterLink :to="{ name: 'developer-portfolio', params: { memberId: row.memberId }, query: { from: 'directory', q: query || undefined } }" class="button-link">
          프로필 <ArrowRight :size="15" aria-hidden="true" />
        </RouterLink>
        <RouterLink v-if="row.availableForNewWork && canStartTrade(auth.member) && row.memberId !== auth.member?.memberId"
          :to="{ name: 'developer-portfolio', params: { memberId: row.memberId }, query: { from: 'directory', q: query || undefined, request: 'yes' } }"
          class="button-link primary request-link">지원 요청</RouterLink>
      </template>
    </GalleryCard>
  </div>
  <div v-if="cursor && !error" class="directory-pagination">
    <button class="directory-more" type="button" :disabled="busy" @click="load(true)">
      {{ busy ? '불러오는 중…' : '개발자 더 보기' }}
      <ChevronDown :size="17" aria-hidden="true" />
    </button>
  </div>
</template>

<style scoped>
.directory-search { display: flex; align-items: end; gap: 8px; margin-bottom: 18px; max-width: 540px; }
.directory-search label { flex: 1; min-width: 0; }
.directory-search button { flex: none; }
.directory-grid {
  grid-template-columns:repeat(auto-fill,minmax(min(100%, max(300px, (100% - 48px) / 3)),1fr));
  gap:24px;
}
.directory-grid :deep(.gallery-card-cover) { padding:22px 22px 0; }
.directory-grid :deep(.gallery-card-content) { padding:16px 22px 22px; }
.directory-grid :deep(.gallery-card-title) { font-size:20px; }
.directory-grid :deep(.gallery-card-actions) { padding-top:16px; }
.directory-headline { line-height:1.6; word-break:keep-all; }
.directory-pagination { display:flex; align-items:center; justify-content:center; gap:20px; margin:32px auto 12px; }
.directory-pagination::before,.directory-pagination::after {
  content:''; flex:1; max-width:180px; height:1px; background:var(--border);
}
.team-app .directory-more {
  min-width:184px; min-height:46px; gap:10px; border-radius:999px;
  padding:10px 24px; font-weight:650; background:var(--paper);
}
.team-app .directory-more:hover:not(:disabled) { background:var(--soft); border-color:#b8bcc3; }
@media(max-width:680px) {
  .directory-grid { gap:16px; }
  .directory-grid :deep(.gallery-card-cover) { padding:18px 18px 0; }
  .directory-grid :deep(.gallery-card-content) { padding:14px 18px 18px; }
}
.request-link { margin-left:auto; }
</style>

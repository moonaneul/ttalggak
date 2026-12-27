<script setup lang="ts">
import { sampleLabel } from './recommendations/fit'
import { displayText } from "./display-label"
import { computed, inject, ref, watch } from 'vue'
import { ApiError } from './session-api-client'
import { errorMessage, profileFeedback, setFeedbackHidden, type PublishedFeedback, tagNames, type FeedbackProfile } from './policy-api'


const props = defineProps<{ member: string; label: string; inline?: boolean; showProfile?: boolean }>()
const emit = defineEmits<{ score:[average: number | null, count: number, sample: string] }>()
const demo = inject('testEnvironment', ref(false))
const expanded = ref(Boolean(props.inline))
const profile = ref<FeedbackProfile | null>(null)
const highlights = computed(() => {
  const counts = new Map<string,number>()
  for (const item of profile.value?.items ?? []) {
    if (item.hidden) continue
    for (const tag of new Set(item.tags)) counts.set(tag, (counts.get(tag) ?? 0) + 1)
  }
  return Array.from(counts).sort((a,b) => b[1]-a[1]).slice(0,3)
})
const busy = ref(false)
const error = ref('')
const notice = ref('')
let attempt: { id: string; hidden: boolean; key: string } | undefined

async function load(more = false) {
  if (busy.value) return
  busy.value = true
  error.value = notice.value = ''
  if (!more) profile.value = null
  try {
    const page = await profileFeedback(props.member, profile.value?.nextCursor)
    if (profile.value) page.items = [...profile.value.items, ...page.items]
    profile.value = page
    emit('score', page.averageRating ?? null, page.ratingCount ?? 0, sampleLabel(page.demoReviews))
  } catch (e) {
    if (e instanceof ApiError && [401, 403, 404].includes(e.status)) profile.value = null
    error.value = e instanceof ApiError && e.status === 404 ? '현재 볼 수 있는 공개 프로필이 없어요.' : errorMessage(e)
  } finally {
    busy.value = false
  }
}

watch(demo, enabled => { if (props.inline && enabled) void load() }, { immediate: true })

function toggle() {
  expanded.value = !expanded.value
  if (expanded.value) load()
}
async function changeVisibility(item: PublishedFeedback) {
  if (busy.value || !profile.value?.canHide) return
  const id = item.feedbackId
  const hidden = !item.hidden
  if (attempt?.id !== id || attempt.hidden !== hidden) attempt = { id, hidden, key: crypto.randomUUID() }
  busy.value = true
  error.value = notice.value = ''
  try {
    await setFeedbackHidden(props.member, id, hidden, attempt.key)
    item.hidden = hidden
    notice.value = hidden ? '후기를 숨겼어요. 별점은 평균에 포함돼요.' : '후기를 다시 공개했어요.'
    attempt = undefined
  } catch (e) {
    if (e instanceof ApiError && e.status === 404) {
      // The entry may have disappeared while the profile is still public.
      profile.value = null
      attempt = undefined
      busy.value = false
      await load()
      if (profile.value) notice.value = '신고할 수 없는 후기예요. 최신 공개 목록을 불러왔어요.'
      return
    }
    if (e instanceof ApiError && [401, 403].includes(e.status)) profile.value = null
    error.value = errorMessage(e)
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <div v-if="demo" class="profile-feedback" :class="{ panel: inline }">
    <button v-if="!inline" type="button" :disabled="busy" :aria-expanded="expanded" @click="toggle">{{ label }}{{ expanded ? ' 접기' : '' }}</button>
    <section v-if="expanded" :class="{ 'inline-feedback': inline }" :aria-label="label" :aria-busy="busy">
      <div class="section-heading">
        <h2 v-if="inline">{{ label }}</h2>
        <button v-if="!busy" type="button" class="policy-link" @click="load()">새로고침</button>
      </div>
      <p v-if="error" role="alert" class="error">{{ error }}</p>
      <p v-if="busy || notice" role="status">{{ busy ? '확인 중…' : notice }}</p>

      <template v-if="profile">
        <template v-if="!inline || showProfile">
          <h3>{{ profile.headline }}</h3>
          <p v-if="profile.bio">{{ displayText(profile.bio) }}</p>
          <h4>거래를 마치고 받은 후기</h4>
        </template>
        <p v-if="profile.ratingCount && profile.averageRating != null" class="score"><strong>★ {{ profile.averageRating.toFixed(1) }}</strong> / 5 · {{ profile.ratingCount }}명 평가</p>
        <details v-if="profile.demoReviews?.length" class="samples">
          <summary>{{ sampleLabel(profile.demoReviews) }}</summary>
          <p>시연용으로 만든 예시예요. 실제 거래 평점과 추천 점수에는 포함되지 않아요.</p>
          <article v-for="(review,i) in profile.demoReviews" :key="i">
            <b>★ {{ review.rating }} / 5 · 시연 후기</b>
            <p>{{ review.body }}</p>
          </article>
        </details>
        <p v-if="!profile.items.length && !profile.nextCursor && !profile.demoReviews?.length">공개된 후기가 없어요.</p>
        <div v-if="highlights.length" class="highlights">
          <strong>받은 후기 키워드</strong>
          <div v-for="[tag,count] in highlights" :key="tag" class="tag-count">
            <span>{{ tagNames[tag] ?? tag }}</span>
            <progress :value="count" :max="profile.items.length" :aria-label="tagNames[tag] ?? tag" />
            <b>{{ count }}건</b>
          </div>
        </div>
        <article v-for="item in profile.items"  :key="item.feedbackId">
          <div class="section-heading">
            <span v-if="item.rating" class="item-score"><b>★ {{ item.rating }}</b> / 5</span>
            <span v-if="item.hidden" class="badge">나만 보기</span>
            <button v-if="profile.canHide" type="button" class="policy-link" :disabled="busy" @click="changeVisibility(item)">{{ item.hidden ? '다시 공개' : '후기 숨기기' }}</button>
          </div>
          <p>{{ item.body }}</p>
          <span v-for="tag in item.tags" :key="tag" class="badge">{{ tagNames[tag] ?? tag }}</span>
        </article>
        <button v-if="profile.nextCursor" type="button" :disabled="busy" @click="load(true)">후기 더 보기</button>
      </template>
    </section>
  </div>
</template>

<style scoped>
.samples { padding:14px; background:var(--soft); border-radius:12px; margin-block:12px; }
.samples summary { cursor:pointer; font-weight:700; }
.samples > p { margin-top:10px; font-size:14px; }
.profile-feedback { margin-top: 14px; overflow-wrap: anywhere; }
section, article { border-top: 1px solid var(--border); padding-top: 12px; margin-top: 12px; }
p { white-space: pre-wrap; }
.inline-feedback { border-top: 0; padding-top: 0; margin-top: 0; }
.inline-feedback h2 { margin-bottom: 10px; }
.badge { margin: 0 6px 6px 0; }
.highlights { display:grid; gap:10px; padding:18px; border-radius:12px; background:var(--soft); margin:12px 0; font-size:14px; }
.tag-count { display:grid; align-items:center; grid-template-columns:minmax(0,10rem) minmax(36px,1fr) auto; gap:10px; }
.tag-count progress { accent-color:var(--green-text); height:10px; width:100%; }
article { border:1px solid var(--border); padding:16px; border-radius:12px; }
.score { display:flex; align-items:center; flex-wrap:wrap; gap:6px; color:var(--muted); font-size:14px; }
.score strong { color:#93600d; font-size:24px; }
.profile-feedback article .section-heading { margin-bottom:0; font-size:14px; }
article p { font-size:16px; margin:10px 0 12px; line-height:1.7; }
.profile-feedback .score { display:flex; align-items:baseline; gap:6px; }
.profile-feedback .score strong { font-size:22px; }
.item-score { font-size:13px; color:var(--muted); }
.item-score b { color:var(--ink); font-size:16px; }
.profile-feedback article .section-heading { display:flex; align-items:center; flex-wrap:wrap; gap:10px; }
.profile-feedback article .badge { background:var(--soft); color:var(--ink); }
</style>

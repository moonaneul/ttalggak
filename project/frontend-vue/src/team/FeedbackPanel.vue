<script setup lang="ts">
import HelpTip from './HelpTip.vue'
import { inject, nextTick, ref, watch } from 'vue'

import { ApiError } from './session-api-client'
import { tagNames, errorMessage, readFeedback, reportFeedback, submitFeedback, type FeedbackView } from './policy-api'

const props = defineProps<{ workspace: string; autoOpen?: boolean; readOnly?: boolean }>()
const demo = inject('testEnvironment', ref(false))
const expanded = ref(false)
const section = ref<HTMLElement>()
const data = ref<FeedbackView | null>(null)
const busy = ref(false)
const error = ref('')
const rating = ref<number | null>(null)
const body = ref('')
const tags = ref<string[]>([])
const acknowledged = ref(false)
const notice = ref('')
let attempt: { signature: string; key: string } | undefined
function commandKey(input: unknown) {
  const signature = JSON.stringify([props.workspace, input])
  if (attempt?.signature !== signature) attempt = { signature, key: crypto.randomUUID() }
  return attempt.key
}

async function run(action: () => Promise<FeedbackView>) {
  if (busy.value) return
  busy.value = true
  error.value = notice.value = ''
  try {
    data.value = await action()
    attempt = undefined
    if (data.value.mine) {
      body.value = ''
      tags.value = []
      acknowledged.value = false
    }
  } catch (e) {
    if (e instanceof ApiError && [401, 403, 404].includes(e.status)) data.value = null
    error.value = e instanceof ApiError && e.status === 404
      ? '후기 설정과 프로젝트 참여 상태를 확인해 주세요.' : errorMessage(e)
  } finally {
    busy.value = false
  }
}

function refresh() {
  return run(() => readFeedback(props.workspace))
}

watch([demo, () => props.autoOpen], async ([enabled, autoOpen]) => {
  if (!enabled || !autoOpen) return
  expanded.value = true
  await nextTick()
  section.value?.focus()
  await refresh()
}, { immediate: true })

function toggle() {
  expanded.value = !expanded.value
  if (expanded.value) refresh()
}
function submit() {
  if (props.readOnly || !data.value || data.value.mine || !acknowledged.value || !body.value.trim()) return
  if (data.value.ratingAvailable && !rating.value) return
  const input = { ...(data.value.ratingAvailable && rating.value ? { rating: rating.value } : {}), body: body.value.trim(), tags: [...tags.value], confirmProfileSharing: true as const }
  return run(async () => {
    try {
      return await submitFeedback(props.workspace, input, commandKey(input))
    } catch (e) {
      if (!(e instanceof ApiError && e.status === 409 && e.code === 'STATE_CONFLICT')) throw e
      // A different tab may have already submitted the only allowed entry.
      data.value = null
      const saved = await readFeedback(props.workspace)
      if (!saved.mine) throw e
      notice.value = '이미 제출한 후기를 불러왔어요. 이 탭의 내용은 저장되지 않았어요.'
      return saved
    }
  })
}
function report(reason: string, evidenceUrl?: string) {
  if (props.readOnly || !data.value?.received || !reason) return
  return run(async () => {
    try {
      return await reportFeedback(props.workspace, reason, commandKey({ reason, evidenceUrl }), evidenceUrl)
    } catch (e) {
      if (!(e instanceof ApiError && e.status === 404)) throw e
      data.value = null
      const latest = await readFeedback(props.workspace)
      if (!latest.reported) throw e
      return latest
    }
  })
}
</script>

<template>
  <div v-if="demo" class="feedback">
    <h3 v-if="autoOpen" class="sr-only">거래 후기</h3>
    <button v-else type="button" :aria-expanded="expanded" :disabled="busy" @click="toggle">
      {{ expanded ? '거래 후기 접기' : '거래 후기 작성 및 확인' }}
    </button>
    <section v-if="expanded" ref="section" aria-label="거래 후기" :aria-busy="busy" tabindex="-1">
      <p v-if="error" role="alert" class="error">{{ error }}</p>
      <p v-if="busy" role="status">후기를 확인하고 있어요.</p>
      <p v-if="notice" role="status">{{ notice }}</p>
      <button v-if="!busy && (error || data?.mine)" type="button" @click="refresh">후기 새로고침</button>
      <form v-if="data && !data.mine && !readOnly" @submit.prevent="submit">
        <fieldset v-if="data.ratingAvailable" class="rating-picker" :disabled="busy">
          <legend>이번 거래는 어땠나요?</legend>
          <label v-for="n in 5" :key="n" :class="{ lit: n <= (rating ?? 0) }">
            <input v-model="rating" type="radio" name="rating" :value="n" :aria-label="n + '점'" required>
            <span aria-hidden="true">★</span>
          </label>
          <strong v-if="rating">{{ rating }} / 5</strong>
        </fieldset>
        <fieldset :disabled="busy">
          <legend><HelpTip label="후기 공개"><template #anchor>좋았던 점 <span class="tag-count">{{ tags.length }} / 3</span></template>서로 후기를 남기면 공개돼요.</HelpTip></legend>
          <div class="tags">
            <label v-for="(label, code) in tagNames" :key="code" class="choice">
              <input v-model="tags" type="checkbox" :value="code" :disabled="tags.length >= 3 && !tags.includes(code)">
              {{ label }}
            </label>
          </div>
          <label>함께 일한 소감
            <textarea v-model="body" required maxlength="300" rows="4" placeholder="함께 일한 경험을 적어 주세요." />
          </label>
          <small class="muted">{{ body.length }}/300자. 개인정보, 연락처, 링크는 적지 마세요.</small>
          <label class="choice">
            <input v-model="acknowledged" type="checkbox">{{ data.ratingAvailable ? '별점과 후기가' : '후기와 태그가' }} 상대방 프로필에 공개될 수 있으며 제출 후 수정할 수 없음을 확인했어요.
          </label>
          <button class="primary" type="submit" :disabled="busy || (data.ratingAvailable && !rating) || !body.trim() || !acknowledged">후기 제출</button>
        </fieldset>
      </form>
      <template v-else-if="data?.mine">
        <div v-for="item in [data.mine, data.received]" :key="item === data.mine ? 'mine' : 'received'">
          <template v-if="item">
            <h4>{{ item === data.mine ? '내가 남긴 후기' : '받은 후기' }}</h4>
            <strong v-if="item.rating">★ {{ item.rating }} / 5</strong>
            <div class="tags">
              <span v-for="tag in item.tags" :key="tag" class="badge">{{ tagNames[tag] }}</span>
            </div>
            <p class="review-body">{{ item.body }}</p>
          </template>
        </div>
        <p v-if="data.reported" role="status">신고된 후기는 여기와 공개 프로필에서 숨겼어요.</p>
        <p v-else-if="!data.received" role="status">상대방의 후기 대기 중</p>
      </template>
      <p v-else-if="data && readOnly">후기를 작성하려면 숨긴 프로젝트를 복구해 주세요.</p>
    </section>
  </div>
</template>

<style scoped>
.feedback { border:0; margin:0; padding:0; }
fieldset { display: grid; gap: 12px; min-width: 0; padding: 0; border: 0; }
legend, h4 { font-weight: 700; margin: 16px 0 8px; }
.tags, .choice { display: flex; align-items: center; gap: 8px; }
.tags { flex-wrap: wrap; }
.choice { font-weight: 400; font-size: .9rem; }
.choice input { width: auto; }
textarea { box-sizing: border-box; width: 100%; padding: 10px; margin-top: 6px; font: inherit; border: 1px solid var(--border); border-radius: 8px; }
.rating-picker { display:flex; align-items:center; gap:4px; }
.rating-picker label { position:relative; cursor:pointer; color:var(--border); font-size:2rem; }
.rating-picker input { position:absolute; inset:0; opacity:0; width:100%; height:100%; cursor:pointer; }
.rating-picker label:focus-within { outline:2px solid currentColor; outline-offset:2px; }
.rating-picker .lit { color:#ad6600; }
.rating-picker strong { margin-left:10px; }
.review-body { white-space: pre-wrap; overflow-wrap: anywhere; }
.team-app .feedback { padding:24px 0 8px; margin:0; gap:8px; }
.feedback section > form > p { color:var(--muted); font-size:14px; margin:0 0 14px; }
.team-app .feedback .rating-picker { position:relative; display:flex; flex-wrap:wrap; gap:4px; padding:15px 18px; align-items:center; justify-content:center; background:#fff8ed; border:0; border-radius:14px; margin:0; }
.team-app .feedback .rating-picker legend { float:left; width:100%; text-align:center; margin:0; padding:0; font-size:16px; }
.team-app .feedback .rating-picker label { display:flex; align-items:center; justify-content:center; font-size:32px; width:36px; height:44px; color:#d7c7ac; }
.team-app .feedback .rating-picker label.lit { color:#bc6607; }
.team-app .feedback .rating-picker strong { width:100%; text-align:center; margin:0; }
.team-app .feedback .tags .choice { display:inline-flex; border:1px solid var(--border); border-radius:20px; padding:9px 13px; font-weight:550; cursor:pointer; }
.team-app .feedback .tags .choice:has(:checked) { color:var(--green-text); background:var(--green-soft); border-color:currentColor; }
.team-app .feedback .choice { display:flex; font-size:14px; line-height:1.6; }
.team-app .feedback fieldset:not(.rating-picker) { margin-top:16px; border:0; padding:0; background:none; gap:15px; }
.team-app .feedback fieldset button { justify-self:end; }
.team-app .feedback .tag-count { color:var(--muted); font-size:14px; font-weight:500; margin-left:8px; }
.team-app .feedback .rating-picker { padding:22px; background:#f6f7fb; gap:6px; }
.team-app .feedback .rating-picker label { color:#bfc6d2; transition:transform .15s ease; }
.team-app .feedback .rating-picker label.lit { color:#d8871c; }
.team-app .feedback .rating-picker label:hover { transform:translateY(-2px); }
.team-app .feedback .tags .choice:has(input:disabled) { opacity:.6; cursor:default; }
.team-app .feedback fieldset:not(.rating-picker) { margin-top:22px; gap:16px; }
.team-app .feedback .tags { gap:9px; margin:8px 0; }
.team-app .feedback .tags + label { display:grid; gap:10px; }
.team-app .feedback .tags + label + small { margin-top:-10px; font-size:13px; }
.team-app .feedback fieldset > .choice { padding-top:10px; border:0; align-items:flex-start; }
.team-app .feedback section,.team-app .feedback form { margin:0; padding:0; border:none; }
.team-app .feedback .rating-picker { padding:22px; gap:10px; background:var(--soft); }
.team-app .feedback .rating-picker legend { font-size:19px; }
.team-app .feedback fieldset:not(.rating-picker) { gap:16px; margin:12px 0 0; }
.team-app .feedback .tags { gap:10px; }
.team-app .feedback form button.primary { justify-self:end; }
</style>

<script setup lang="ts">
import { inject, ref, watch } from 'vue'
import { ApiError } from './session-api-client'
import { errorMessage, profileFeedback, reportProfileFeedback, tagNames, type FeedbackProfile } from './policy-api'
import FeedbackReport from './FeedbackReport.vue'

const props = defineProps<{ member: string; label: string; inline?: boolean }>()
const demo = inject('testEnvironment', ref(false))
const expanded = ref(Boolean(props.inline))
const profile = ref<FeedbackProfile | null>(null)
const busy = ref(false)
const error = ref('')
const notice = ref('')
let attempt: { id: string; reason: string; evidenceUrl?: string; key: string } | undefined

async function load(more = false) {
  if (busy.value) return
  busy.value = true
  error.value = notice.value = ''
  if (!more) profile.value = null
  try {
    const page = await profileFeedback(props.member, profile.value?.nextCursor)
    if (profile.value) page.items = [...profile.value.items, ...page.items]
    profile.value = page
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
async function report(id: string, reason: string, evidenceUrl?: string) {
  if (busy.value || !profile.value || !reason) return
  busy.value = true
  error.value = notice.value = ''
  if (attempt?.id !== id || attempt.reason !== reason || attempt.evidenceUrl !== evidenceUrl) attempt = { id, reason, evidenceUrl, key: crypto.randomUUID() }
  try {
    await reportProfileFeedback(props.member, id, reason, attempt.key, evidenceUrl)
    profile.value.items = profile.value.items.filter(item => item.feedbackId !== id)
    notice.value = '신고를 기록하고 후기를 숨겼어요.'
    attempt = undefined
  } catch (e) {
    if (e instanceof ApiError && [401, 403, 404].includes(e.status)) profile.value = null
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
      <h2 v-if="inline">{{ label }}</h2>
      <p v-if="error" role="alert" class="error">{{ error }}</p>
      <p v-if="busy || notice" role="status">{{ busy ? '확인 중…' : notice }}</p>
      <button v-if="!busy" type="button" @click="load()">{{ inline ? '후기 새로고침' : '프로필 새로고침' }}</button>
      <template v-if="profile">
        <template v-if="!inline">
          <h3>{{ profile.headline }}</h3>
          <p v-if="profile.bio">{{ profile.bio }}</p>
          <h4>완료한 거래에서 받은 후기</h4>
        </template>
        <p v-if="!profile.items.length && !profile.nextCursor">공개된 후기가 없어요.</p>
        <article v-for="item in profile.items" :key="item.feedbackId">
          <span v-for="tag in item.tags" :key="tag" class="badge">{{ tagNames[tag] }}</span>
          <p>{{ item.body }}</p>
          <FeedbackReport :busy="busy" @report="(reason, evidenceUrl) => report(item.feedbackId, reason, evidenceUrl)" />
        </article>
        <button v-if="profile.nextCursor" type="button" :disabled="busy" @click="load(true)">후기 더 보기</button>
      </template>
    </section>
  </div>
</template>

<style scoped>
.profile-feedback { margin-top: 14px; overflow-wrap: anywhere; }
section, article { border-top: 1px solid var(--border); padding-top: 12px; margin-top: 12px; }
p { white-space: pre-wrap; }
.inline-feedback { border-top: 0; padding-top: 0; margin-top: 0; }
.inline-feedback h2 { margin-bottom: 10px; }
.badge { margin: 0 6px 6px 0; }
</style>

<script setup lang="ts">
import { inject, nextTick, ref, watch } from 'vue'
import FeedbackReport from './FeedbackReport.vue'
import { ApiError } from './session-api-client'
import { tagNames, errorMessage, readFeedback, reportFeedback, submitFeedback, type FeedbackView } from './policy-api'

const props = defineProps<{ workspace: string; autoOpen?: boolean; readOnly?: boolean }>()
const demo = inject('testEnvironment', ref(false))
const expanded = ref(false)
const section = ref<HTMLElement>()
const data = ref<FeedbackView | null>(null)
const busy = ref(false)
const error = ref('')
const body = ref('')
const tags = ref<string[]>([])
const acknowledged = ref(false)
let attempt: { signature: string; key: string } | undefined
function commandKey(input: unknown) {
  const signature = JSON.stringify([props.workspace, input])
  if (attempt?.signature !== signature) attempt = { signature, key: crypto.randomUUID() }
  return attempt.key
}

async function run(action: () => Promise<FeedbackView>) {
  if (busy.value) return
  busy.value = true
  error.value = ''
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
      ? '후기를 불러오지 못했어요. 이 프로젝트에 참여한 계정인지 확인하고 ‘후기 새로고침’을 눌러 주세요.' : errorMessage(e)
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
  const input = { body: body.value.trim(), tags: [...tags.value], confirmProfileSharing: true as const }
  return run(() => submitFeedback(props.workspace, input, commandKey(input)))
}
function report(reason: string, evidenceUrl?: string) {
  if (props.readOnly || !data.value?.received || !reason) return
  return run(() => reportFeedback(props.workspace, reason, commandKey({ reason, evidenceUrl }), evidenceUrl))
}
</script>

<template>
  <div v-if="demo" class="feedback">
    <button type="button" :aria-expanded="expanded" :disabled="busy" @click="toggle">
      {{ expanded ? '거래 후기 접기' : '거래 후기 작성 및 확인' }}
    </button>
    <section v-if="expanded" ref="section" aria-label="거래 후기" :aria-busy="busy" tabindex="-1">
      <p v-if="error" role="alert" class="error">{{ error }}</p>
      <p v-if="busy" role="status">후기를 확인하고 있어요.</p>
      <button v-if="!busy && (error || data?.mine)" type="button" @click="refresh">후기 새로고침</button>
      <form v-if="data && !data.mine && !readOnly" @submit.prevent="submit">
        <p>두 사람 모두 후기를 제출하면 서로의 후기를 볼 수 있어요. 제출 후에는 수정할 수 없어요.</p>
        <fieldset :disabled="busy">
          <legend>함께 일하며 좋았던 점 (선택, 최대 3개)</legend>
          <div class="tags">
            <label v-for="(label, code) in tagNames" :key="code" class="choice">
              <input v-model="tags" type="checkbox" :value="code" :disabled="tags.length >= 3 && !tags.includes(code)">
              {{ label }}
            </label>
          </div>
          <label>거래 후기
            <textarea v-model="body" required maxlength="300" rows="4" placeholder="함께 일한 경험을 적어 주세요." />
          </label>
          <small class="muted">{{ body.length }}/300자. 개인정보, 연락처, 링크는 적지 마세요.</small>
          <label class="choice">
            <input v-model="acknowledged" type="checkbox">상대방의 공개 개발자 프로필에 후기와 태그가 표시될 수 있고, 제출 후 수정할 수 없음을 확인했어요.
          </label>
          <button type="submit" :disabled="busy || !body.trim() || !acknowledged">후기 제출</button>
        </fieldset>
      </form>
      <template v-else-if="data?.mine">
        <div v-for="item in [data.mine, data.received]" :key="item === data.mine ? 'mine' : 'received'">
          <template v-if="item">
            <h4>{{ item === data.mine ? '내가 남긴 후기' : '받은 후기' }}</h4>
            <div class="tags">
              <span v-for="tag in item.tags" :key="tag" class="badge">{{ tagNames[tag] }}</span>
            </div>
            <p class="review-body">{{ item.body }}</p>
          </template>
        </div>
        <p v-if="data.reported" role="status">신고된 후기는 여기와 공개 프로필에서 숨겼어요.</p>
        <p v-else-if="!data.received" role="status">상대방이 후기를 제출하면 여기에서 확인할 수 있어요.</p>
        <FeedbackReport v-else-if="!readOnly" :busy="busy" @report="report" />
      </template>
      <p v-else-if="data && readOnly">후기를 작성하려면 보관함에서 프로젝트를 복구해 주세요.</p>
    </section>
  </div>
</template>

<style scoped>
.feedback { border-top: 1px solid var(--border); margin-top: 14px; padding-top: 12px; }
fieldset { display: grid; gap: 12px; min-width: 0; padding: 0; border: 0; }
legend, h4 { font-weight: 700; margin: 16px 0 8px; }
.tags, .choice { display: flex; align-items: center; gap: 8px; }
.tags { flex-wrap: wrap; }
.choice { font-weight: 400; font-size: .9rem; }
.choice input { width: auto; }
textarea { box-sizing: border-box; width: 100%; padding: 10px; margin-top: 6px; font: inherit; border: 1px solid var(--border); border-radius: 8px; }
.review-body { white-space: pre-wrap; overflow-wrap: anywhere; }
</style>

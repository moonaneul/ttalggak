<script setup lang="ts">
import RequestText from '../RequestText.vue'
import CompletionDate from '../CompletionDate.vue'
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { mutate } from '../session-api-client'
import { errorMessage, type Posting } from '../policy-api'
const router = useRouter(), title = ref(''), brief = ref(''), feature = ref(''), details = ref(''), budget = ref('NEGOTIABLE'), amount = ref<number | null>(null), completion = ref(''), recruit = ref(''), confirmed = ref(false), error = ref(''), busy = ref(false)
type Draft = { draftId: string; rowVersion: number; items: { itemId: string; itemKey: string }[] }
let draft: Draft | null = null, savedBody = '', draftAttempt: { body: string; key: string } | null = null, publishAttempt: { body: string; key: string } | null = null
async function submit() {
  if (busy.value || !confirmed.value) return
  busy.value = true; error.value = ''
  try {
    const deadline = new Date(recruit.value); if (!Number.isFinite(deadline.getTime()) || deadline.getTime() <= Date.now()) throw new Error('모집 마감일을 현재보다 이후로 선택해 주세요.')
    const item = { itemId: draft?.items[0]?.itemId, itemKey: draft?.items[0]?.itemKey ?? 'main_feature', kind: 'FEATURE', audience: 'COMMON', title: feature.value.trim(), text: details.value.trim(), state: 'KNOWN' }
    const input = { title: title.value.trim(), brief: brief.value.trim(), items: [item], budgetMode: budget.value, budgetAmountWon: budget.value === 'AMOUNT' ? amount.value : null, deadlineMode: completion.value ? 'DATE' : 'NEGOTIABLE', desiredCompletionDate: completion.value || null }
    const body = JSON.stringify(input)
    if (savedBody !== body) {
      const request = { ...input, ...(draft ? { expectedVersion: draft.rowVersion } : {}) }; const fingerprint = JSON.stringify(request)
      if (draftAttempt?.body !== fingerprint) draftAttempt = { body: fingerprint, key: crypto.randomUUID() }
      draft = await mutate<Draft>(draft ? '/drafts/' + draft.draftId : '/drafts', draft ? 'PATCH' : 'POST', request, draftAttempt.key); savedBody = JSON.stringify({ ...input, items: [{ ...item, itemId: draft.items[0].itemId, itemKey: draft.items[0].itemKey }] })
    }
    if (!draft) throw new Error('작성한 내용을 먼저 확인해 주세요.')
    const publish = { draftId: draft.draftId, expectedDraftVersion: draft.rowVersion, recruitDeadline: deadline.toISOString(), confirmPublicContent: true }; const fingerprint = JSON.stringify(publish)
    if (publishAttempt?.body !== fingerprint) publishAttempt = { body: fingerprint, key: crypto.randomUUID() }
    const posted = await mutate<Posting>('/postings', 'POST', publish, publishAttempt.key); await router.replace('/postings/' + posted.postingId)
  } catch (e) { error.value = errorMessage(e) } finally { busy.value = false }
}
</script>
<template>
  <div class="page-head"><div><p class="eyebrow">필요한 작업을 알려주세요</p><h1>새 공고 작성</h1><p class="muted">AI 도움 없이도 직접 작성하고 모집할 수 있어요.</p></div><RouterLink to="/postings" class="text-link">내 공고로 돌아가기</RouterLink></div>
  <section class="panel"><p v-if="error" role="alert" class="error">{{ error }}</p><form class="fields" @submit.prevent="submit">
    <RequestText label="공고 제목" v-model="title" :limit="160" required />
    <RequestText label="어떤 작업이 필요한가요?" v-model="brief" :rows="4" :limit="4000" required />
    <RequestText label="주요 기능 이름" v-model="feature" :limit="160" required />
    <RequestText label="주요 기능 설명" v-model="details" :rows="3" :limit="2000" required />
    <div class="form-grid"><label>예산<select v-model="budget" aria-label="예산"><option value="NEGOTIABLE">협의</option><option value="AMOUNT">금액 입력</option></select></label><label v-if="budget === 'AMOUNT'">예산 금액(원)<input v-model.number="amount" type="number" min="1" max="999999999999999" step="1" required></label><CompletionDate v-model="completion" label="희망 완료일(선택)" aria-describedby="createpostingpage-help-1" /><small id="createpostingpage-help-1">날짜를 비워두면 협의로 표시돼요.</small><label>모집 마감일<input v-model="recruit" type="datetime-local" required></label></div><label class="check"><input v-model="confirmed" type="checkbox" required>입력한 내용을 공개 공고로 게시하는 데 동의합니다.</label><button class="primary" :disabled="busy || !confirmed">{{ busy ? '공고를 등록하는 중…' : '공고 게시' }}</button></form></section>
</template>

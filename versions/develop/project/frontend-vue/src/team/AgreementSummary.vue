<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import type { Agreement } from './change-api'
import { getVersion, type Proposal } from './intake-api'
import { signedWon, won } from './contract-format'
const props = defineProps<{ agreement: Agreement; hasDelivery?: boolean; proposal?: Proposal | null }>()
const emit = defineEmits<{ delivery: [] }>()
const initial = ref<Agreement | null>(props.agreement.versionNo === 1 ? props.agreement : null)
const loading = ref(false)
const failed = ref(false)
let disposed = false
const cumulative = computed(() => initial.value ? props.agreement.contract.amountWon - initial.value.contract.amountWon : null)
const pending = computed(() => props.proposal?.status === 'PENDING' && props.proposal.basisCurrent &&
  props.proposal.contract.terms.change?.baseSnapshotHash === props.agreement.snapshotHash ? props.proposal : null)
async function loadInitial() {
  if (initial.value || loading.value || disposed) return
  loading.value = true
  failed.value = false
  try {
    const version = await getVersion(props.agreement.workspaceId, 1)
    if (version.workspaceId !== props.agreement.workspaceId || version.versionNo !== 1 || !Number.isSafeInteger(version.contract.amountWon)) throw new Error('Invalid initial contract')
    if (!disposed) initial.value = version
  } catch { if (!disposed) failed.value = true }
  finally { if (!disposed) loading.value = false }
}
onMounted(loadInitial)
onUnmounted(() => { disposed = true })
</script>

<template>
  <section class="agreement-overview" :class="{ 'with-proposal': pending }" aria-label="현재 확정 계약 요약">
    <div class="overview-main">
      <span class="badge" data-state="COMPLETE">확정 계약 v{{ agreement.versionNo }}</span>
      <p>현재 확정 계약금</p>
      <strong>{{ won(agreement.contract.amountWon) }}</strong>
      <span class="overview-duration">작업 기간 {{ agreement.contract.durationDays }}일</span>
      <button v-if="hasDelivery" type="button" class="text-link delivery-shortcut" @click="emit('delivery')">납품본 확인 →</button>
    </div>
    <dl class="overview-totals">
      <div><dt>최초 계약금</dt><dd>{{ initial ? won(initial.contract.amountWon) : failed ? '확인 필요' : '확인 중' }}</dd></div>
      <div><dt>누적 확정 변경 금액</dt><dd :class="cumulative !== null && cumulative !== 0 ? 'accent' : ''">{{ cumulative === null ? failed ? '확인 필요' : '확인 중' : signedWon(cumulative) }}</dd></div>
      <div v-if="failed" class="overview-retry"><p role="status">최초 계약을 확인하지 못했어요.</p><button type="button" @click="loadInitial">다시 확인</button></div>
    </dl>
    <div v-if="pending" class="overview-pending" aria-label="선택한 미확정 변경 제안">
      <span class="badge" data-state="PENDING">선택한 변경 제안 · 합의 전</span>
      <p>제안 증감 <strong>{{ signedWon(pending.contract.amountWon - agreement.contract.amountWon) }}</strong></p>
      <small>양측 동의 시 적용 금액</small><strong class="pending-total">{{ won(pending.contract.amountWon) }}</strong>
      <span class="overview-duration">작업 기간 {{ pending.contract.durationDays }}일</span>
    </div>
    <p class="overview-note">{{ pending ? '변경 제안은 양측이 동의하기 전까지 현재 확정 계약금에 반영되지 않아요.' : '양측이 동의한 금액이 적용되어 있어요. 협의 중인 변경 제안은 변경 요청에서 확인할 수 있어요.' }}</p>
  </section>
</template>

<style scoped>
.agreement-overview { display: grid; grid-template-columns: minmax(0,1.18fr) minmax(0,1fr); gap: 16px; padding: clamp(14px,2vw,20px); margin: 0 0 20px; border: 1px solid var(--border); border-radius: 15px; background: var(--paper); }
.agreement-overview.with-proposal { grid-template-columns: minmax(0,1.1fr) minmax(0,.85fr) minmax(0,1fr); }
.overview-pending { background: var(--accent-soft); border: 1px solid var(--accent); border-radius: 11px; padding: 11px 13px; display: grid; align-content: start; gap: 5px; min-width: 0; }
.overview-pending p { font-size: 13px; margin: 0; }
.overview-pending p strong, .pending-total { color: var(--accent); }
.pending-total { font-size: clamp(20px,2.3vw,27px); overflow-wrap: anywhere; letter-spacing: -.03em; }
.overview-pending small { font-size: 12px; color: var(--muted); }
.overview-main { display: grid; gap: 7px; align-content: start; min-width: 0; }
.overview-main p { margin: 4px 0 0; color: var(--muted); font-size: 14px; font-weight: 650; }
.overview-main strong { font-size: clamp(26px,4vw,37px); line-height: 1.16; letter-spacing: -.04em; overflow-wrap: anywhere; font-variant-numeric: tabular-nums; }
.delivery-shortcut { justify-self: start; min-height: 0; padding: 0; border: 0; background: none; }
.overview-duration { color: var(--muted); font-size: 14px; }
.overview-totals { display: grid; gap: 0; margin: 0; min-width: 0; background: var(--soft); border-radius: 11px; padding: 12px 15px; }
.overview-totals > div:not(.overview-retry) { min-width: 0; padding: 8px 0; }
.overview-totals > div + div { border-top: 1px solid var(--border); }
.overview-totals dt { color: var(--muted); font-size: 13px; }
.overview-totals dd { margin: 4px 0 0; font-size: 19px; font-weight: 760; overflow-wrap: anywhere; font-variant-numeric: tabular-nums; }
.accent { color: var(--accent); }
.overview-note { grid-column: 1/-1; margin: 0; color: var(--muted); font-size: 13px; }
.overview-retry { padding-top: 8px; display: flex; flex-wrap: wrap; align-items: center; gap: 8px; }
.overview-retry p { margin: 0; font-size: 13px; }
@media(max-width: 760px) { .agreement-overview, .agreement-overview.with-proposal { grid-template-columns: 1fr; gap: 12px; } }
</style>

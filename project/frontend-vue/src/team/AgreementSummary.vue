<script setup lang="ts">
import HelpTip from './HelpTip.vue'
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
      <span class="badge" data-state="COMPLETE">{{ agreement.versionNo }}차 계약</span>
      <p>현재 계약 금액</p>
      <strong>{{ won(agreement.contract.amountWon) }}</strong>
      <span class="overview-duration">작업 기간 {{ agreement.contract.durationDays }}일</span>
      <button v-if="hasDelivery" type="button" class="text-link delivery-shortcut" @click="emit('delivery')">납품본 확인 →</button>
    </div>
    <dl class="overview-totals">
      <div><dt>최초 계약 금액</dt><dd>{{ initial ? won(initial.contract.amountWon) : failed ? '확인 필요' : '확인 중' }}</dd></div>
      <div><dt>지금까지 바뀐 금액</dt><dd :class="cumulative !== null && cumulative !== 0 ? 'accent' : ''">{{ cumulative === null ? failed ? '확인 필요' : '확인 중' : signedWon(cumulative) }}</dd></div>
      <div v-if="failed" class="overview-retry"><p role="status">최초 계약을 확인하지 못했어요.</p><button type="button" @click="loadInitial">다시 확인</button></div>
    </dl>
    <div v-if="pending" class="overview-pending" aria-label="아직 합의하지 않은 변경 제안">
      <small><HelpTip label="변경 제안"><template #anchor>양측 동의 시 적용 금액</template>아직 합의 전이에요. 두 분이 동의하면 적용돼요.</HelpTip></small>
      <strong class="pending-total">{{ won(pending.contract.amountWon) }}</strong>
      <div class="proposal-delta">{{ signedWon(pending.contract.amountWon - agreement.contract.amountWon) }} · 작업 기간 {{ pending.contract.durationDays }}일</div>
    </div>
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
.overview-retry { padding-top: 8px; display: flex; flex-wrap: wrap; align-items: center; gap: 8px; }
.overview-retry p { margin: 0; font-size: 13px; }
@media(max-width: 760px) { .agreement-overview, .agreement-overview.with-proposal { grid-template-columns: 1fr; gap: 12px; } }
.team-app .agreement-overview { gap:14px 24px; align-items:center; padding:18px 22px; }
.team-app .agreement-overview:not(.with-proposal) { grid-template-columns:1fr 1.15fr; }
.team-app .overview-main { display:flex; align-items:center; gap:6px 14px; flex-wrap:wrap; }
.team-app .overview-main p { margin:0; }
.team-app .overview-main strong { width:100%; font-size:26px; }
.team-app .overview-totals { display:grid; grid-template-columns:repeat(auto-fit,minmax(min(140px,100%),1fr)); align-items:center; gap:14px; padding:16px; }
.team-app .overview-totals > div { border:0; padding:0; }
.team-app .overview-totals dd { font-size:17px; }
@media(max-width:780px){.team-app .agreement-overview:not(.with-proposal) { grid-template-columns:1fr; } .team-app .overview-totals { grid-template-columns:repeat(2,minmax(0,1fr)); }}
.agreement-overview .overview-pending { display:grid; gap:8px; align-content:center; background:#f2f5fa; color:var(--ink); }
.agreement-overview .overview-pending .pending-total { font-size:24px; font-variant-numeric:tabular-nums; }
.proposal-delta { font-size:14px; color:var(--muted); line-height:1.6; }
</style>

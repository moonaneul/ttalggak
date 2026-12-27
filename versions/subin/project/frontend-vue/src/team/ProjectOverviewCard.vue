<script setup lang="ts">
import PersonMark from './PersonMark.vue'
import { computed, ref } from 'vue'
import { ArrowRight } from 'lucide-vue-next'
import GalleryCard from './GalleryCard.vue'
import PublicFeedback from './PublicFeedback.vue'
import PostingReport from './PostingReport.vue'
import FeedbackPanel from './FeedbackPanel.vue'
import WorkspaceHistory from './WorkspaceHistory.vue'
import NegotiationClose from './NegotiationClose.vue'
import { phaseName, type DashboardProject, type NegotiationResult } from './policy-api'
import { projectLink, taskLabel } from './dashboard-links'

const props = defineProps<{ project: DashboardProject; busy: boolean }>()
defineEmits<{ move: [DashboardProject]; closed: [NegotiationResult] }>()
const showDetails = ref(false)
const destination = computed(() => projectLink(props.project))
</script>

<template>
  <GalleryCard kind="project" :title="project.title" :badge="phaseName(project.phase)" :badge-state="project.phase">
    <p class="gallery-meta">
      <span>내 역할 · {{ project.mySide === 'CLIENT' ? '의뢰인' : '개발자' }}</span>
      <span v-if="project.counterpartNickname" class="counterpart"><PersonMark :name="project.counterpartNickname" :size="28"/>함께하는 사람 · {{ project.counterpartNickname }}</span>
    </p>
    <dl v-if="project.currentRevisionId" class="agreement-facts">
      <div v-if="project.contractVersion != null"><dt>계약</dt><dd>v{{ project.contractVersion }}</dd></div>
      <div v-if="project.agreedAmountWon != null"><dt>계약 총액</dt><dd>{{ project.agreedAmountWon.toLocaleString('ko-KR') }}원</dd></div>
      <div v-if="project.durationDays != null"><dt>기간</dt><dd>{{ project.durationDays }}일</dd></div>
    </dl>
    <p v-if="!project.archived && project.nextAction" class="project-next"><small>{{ project.nextAction.canAct ? '다음 할 일' : '진행 상황' }}</small>{{ taskLabel(project.nextAction) }}</p>
    <p v-if="!project.archived && project.nextAction?.blockedReason" class="muted">{{ project.nextAction.blockedReason }}</p>
    <details class="project-management" @toggle="showDetails = ($event.currentTarget as HTMLDetailsElement).open">
      <summary>이력과 관리</summary>
      <div v-if="showDetails" class="project-details">
        <WorkspaceHistory v-if="project.phase !== 'NEGOTIATION_CLOSED'" :key="project.stateEpoch" :workspace="project.workspaceId"
          :progress-revision="project.mySide === 'DEVELOPER' && project.phase === 'DEVELOPING' && !project.archived ? project.currentRevisionId ?? undefined : undefined" />
        <PublicFeedback v-if="project.counterpartId" :member="project.counterpartId" label="상대방 프로필과 후기" />
        <PostingReport v-if="project.counterpartId" :key="project.counterpartId" :member-id="project.counterpartId" />
        <FeedbackPanel v-if="project.phase === 'CLOSED_NORMAL' && !project.archived" :workspace="project.workspaceId" />
        <NegotiationClose v-if="!project.archived && project.phase === 'NEGOTIATING'"
          :workspace="project.workspaceId" :epoch="project.stateEpoch" :direct="project.entryRoute === 'DIRECT_INVITATION'"
          :disabled="busy" @closed="$emit('closed', $event)" />
        <button v-if="!project.archived" type="button" :disabled="busy" @click="$emit('move', project)">내 보관함으로 이동</button>
      </div>
    </details>
    <template v-if="destination || project.archived" #actions>
      <RouterLink v-if="destination" :to="destination.to" class="button-link primary">
        {{ destination.text }} <ArrowRight :size="15" aria-hidden="true" />
      </RouterLink>
      <button v-if="project.archived" type="button" :disabled="busy" @click="$emit('move', project)">복구</button>
    </template>
  </GalleryCard>
</template>

<style scoped>
.project-next { font-weight: 650; color: #244579; }
.project-next small { margin-right: 9px; color: var(--muted); font-weight: 500; }
.agreement-facts { display:flex; gap:8px 22px; flex-wrap:wrap; margin: 4px 0; padding:12px 14px; background:var(--soft); border-radius:8px; }
.agreement-facts dt { color:var(--muted); font-size:13px; }
.agreement-facts dd { margin:2px 0 0; font-weight:680; }
.project-management { border-top: 1px solid var(--border); padding-top: 10px; }
.project-details { display: grid; gap: 12px; justify-items: start; padding-top: 10px; }
.project-details > :not(button) { width: 100%; min-width: 0; }
</style>

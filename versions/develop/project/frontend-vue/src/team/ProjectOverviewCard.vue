<script setup lang="ts">
import { computed, ref } from 'vue'
import { ArrowRight } from 'lucide-vue-next'
import GalleryCard from './GalleryCard.vue'
import PublicFeedback from './PublicFeedback.vue'
import PostingReport from './PostingReport.vue'
import FeedbackPanel from './FeedbackPanel.vue'
import WorkspaceHistory from './WorkspaceHistory.vue'
import NegotiationClose from './NegotiationClose.vue'
import { phaseName, type DashboardProject, type NegotiationResult } from './policy-api'
import { projectLink } from './dashboard-links'

const props = defineProps<{ project: DashboardProject; busy: boolean }>()
defineEmits<{ move: [DashboardProject]; closed: [NegotiationResult] }>()
const showDetails = ref(false)
const destination = computed(() => projectLink(props.project))
</script>

<template>
  <GalleryCard kind="project" :title="project.title" :badge="phaseName(project.phase)" :badge-state="project.phase">
    <p class="gallery-meta">
      <span>{{ project.mySide === 'CLIENT' ? '의뢰인' : '개발자' }}</span>
      <span v-if="project.counterpartNickname">{{ project.counterpartNickname }}</span>
    </p>
    <p v-if="!project.archived && project.nextAction" class="project-next">{{ project.nextAction.label }}</p>
    <p v-if="!project.archived && project.nextAction?.blockedReason" class="muted">{{ project.nextAction.blockedReason }}</p>
    <details class="project-management" @toggle="showDetails = ($event.currentTarget as HTMLDetailsElement).open">
      <summary>이력과 관리</summary>
      <div v-if="showDetails" class="project-details">
        <p v-if="project.currentRevisionId" class="muted">
          계약 {{ project.contractVersion }}차
          <span v-if="project.agreedAmountWon != null"> / {{ project.agreedAmountWon.toLocaleString('ko-KR') }}원</span>
          <span v-if="project.durationDays != null"> / {{ project.durationDays }}일</span>
        </p>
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
      <RouterLink v-if="destination" :to="destination.to" class="button-link">
        {{ destination.text }} <ArrowRight :size="15" aria-hidden="true" />
      </RouterLink>
      <button v-if="project.archived" type="button" :disabled="busy" @click="$emit('move', project)">복구</button>
    </template>
  </GalleryCard>
</template>

<style scoped>
.project-next { font-weight: 600; }
.project-management { border-top: 1px solid var(--border); padding-top: 10px; }
.project-details { display: grid; gap: 12px; justify-items: start; padding-top: 10px; }
.project-details > :not(button) { width: 100%; min-width: 0; }
</style>

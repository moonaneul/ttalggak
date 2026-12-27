<script setup lang="ts">
import { displayName } from "./display-label"
import WorkspaceHistory from './WorkspaceHistory.vue'
import FeedbackPanel from './FeedbackPanel.vue'
import HelpTip from './HelpTip.vue'
import { computed, ref } from 'vue'
import { ArrowRight, Eye, EyeOff } from 'lucide-vue-next'
import GalleryCard from './GalleryCard.vue'
import PublicFeedback from './PublicFeedback.vue'
import PostingReport from './PostingReport.vue'
import NegotiationClose from './NegotiationClose.vue'
import { phaseName, type DashboardProject, type NegotiationResult } from './policy-api'
import { projectLink, workspaceHistoryRoute } from './dashboard-links'

const props = defineProps<{ project: DashboardProject; busy: boolean }>()
defineEmits<{ move: [DashboardProject]; closed: [NegotiationResult] }>()
const counterpart = ref<HTMLDialogElement>()
const viewing = ref(false)
const showDetails = ref(false)
const destination = computed(() => projectLink(props.project))
</script>

<template>
  <GalleryCard kind="project" :title="project.title" :badge="phaseName(project.phase)" :badge-state="project.phase">
    <div class="gallery-meta project-people">
      <span>내 역할　{{ project.mySide === 'CLIENT' ? '의뢰인' : '개발자' }}</span>
      <div>{{ project.mySide === 'CLIENT' ? '개발자' : '의뢰인' }}
      <button v-if="project.counterpartId" type="button" class="policy-link" aria-haspopup="dialog"
        @click="viewing = true; counterpart?.showModal()">{{ displayName(project.counterpartNickname || '거래 상대') }}</button>
      <span v-else>{{ displayName(project.counterpartNickname) }}</span></div>
    </div>
    <dialog v-if="project.counterpartId" ref="counterpart" class="modal" aria-label="거래 상대" @close="viewing = false">
      <header class="section-heading">
        <h2>{{ displayName(project.counterpartNickname || '거래 상대') }}</h2>
        <button type="button" @click="counterpart?.close()">닫기</button>
      </header>
      <PublicFeedback v-if="viewing" :key="project.counterpartId" :member="project.counterpartId" label="프로필과 후기" inline show-profile />
      <PostingReport :key="project.counterpartId" :member-id="project.counterpartId" />
    </dialog>
    <p v-if="!project.archived && project.nextAction" class="project-next">{{ project.nextAction.label }}</p>
    <p v-if="!project.archived && project.nextAction?.blockedReason" class="muted">{{ project.nextAction.blockedReason }}</p>
    <p v-if="project.currentRevisionId" class="gallery-meta project-terms">
      <strong v-if="project.agreedAmountWon != null">{{ project.agreedAmountWon.toLocaleString('ko-KR') }}원</strong>
      <span v-if="project.durationDays != null">작업 기간 {{ project.durationDays }}일</span>
    </p>
    <NegotiationClose v-if="!project.archived && project.phase === 'NEGOTIATING' && !project.contractEntry"
      :workspace="project.workspaceId" :epoch="project.stateEpoch" :direct="project.entryRoute === 'DIRECT_INVITATION'"
      :disabled="busy" @closed="$emit('closed', $event)" />
    <details class="project-management" @toggle="showDetails = ($event.currentTarget as HTMLDetailsElement).open">
      <summary>이력과 관리</summary>
      <div v-if="showDetails" class="project-details">
        <WorkspaceHistory :key="project.stateEpoch" :workspace="project.workspaceId" />
        <FeedbackPanel v-if="project.phase === 'CLOSED_NORMAL' && !project.archived" :workspace="project.workspaceId" />
      </div>
    </details>
    <template #actions>
      <RouterLink v-if="destination" :to="destination.to" class="button-link primary">
        {{ destination.text }} <ArrowRight :size="15" aria-hidden="true" />
      </RouterLink>
      <RouterLink v-if="!destination" :to="workspaceHistoryRoute(project.workspaceId)" class="button-link">이력 보기</RouterLink>
      <HelpTip class="visibility-help" anchor-only :label="project.archived ? '복구' : '숨기기'">
        <template #anchor="{ id }">
          <button class="visibility" type="button" :disabled="busy" @click="$emit('move', project)"
            :aria-describedby="id" :aria-label="project.archived ? '내 프로젝트로 복구' : '내 목록에서 숨기기'">
            <component :is="project.archived ? Eye : EyeOff" :size="19" aria-hidden="true" />
          </button>
        </template>
        {{ project.archived ? '복구하면 ‘내 프로젝트’에 다시 보여요.' : '내 목록에서만 숨겨요. ‘숨긴 프로젝트’에서 복구할 수 있어요.' }}
        상대방의 목록은 그대로예요.
      </HelpTip>
    </template>
  </GalleryCard>
</template>

<style scoped>
.project-management { border-top: 1px solid var(--border); padding-top: 10px; }
.project-details { display: grid; gap: 12px; padding-top: 10px; }
.team-app .project-people { display:grid; gap:5px; color:var(--muted); font-size:14px; }
.project-people div { display:flex; align-items:center; gap:14px; }
.team-app .project-people button { font-size:14px; padding:0; min-height:26px; }
.team-app .project-next { margin:6px 0; font-size:15px; }
.visibility-help { margin-inline-start:auto; }
.team-app .visibility { background:transparent; }
.project-next { font-weight: 600; }
.visibility { color:var(--muted); border:0; }
.team-app .project-people { gap:9px; padding-block:6px; }
.team-app .project-terms { display:flex; flex-wrap:wrap; align-items:center; gap:8px 16px; margin:0; padding-block:6px; }
.project-terms strong { font-size:18px; color:var(--ink); }
.modal :deep(.profile-feedback.panel) { padding:0; border:0; margin:16px 0; box-shadow:none; }
.modal :deep(.profile-feedback h2) { font-size:16px; }
.modal :deep(.profile-feedback .section-heading) { display:flex; flex-wrap:wrap; align-items:center; gap:8px; }
.modal :deep(.score) { margin-block:8px; }
</style>

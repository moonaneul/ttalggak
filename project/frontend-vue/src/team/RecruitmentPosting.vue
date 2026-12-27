<script setup lang="ts">
import { displayName, displayText } from "./display-label"
import { daysUntil } from './application-review'
import type { Posting } from './recruitment'
import { postingState } from './policy-api'

withDefaults(defineProps<{
  posting: Posting
  labels: Record<string, string>
  budget: string
  deadline: string
  heading?: 'h1' | 'h2'
}>(), { heading: 'h1' })
</script>

<template>
  <article class="panel posting-overview">
    <header class="posting-heading">
      <div>
        <div class="posting-byline">
          <span class="badge" :data-state="posting.status">{{ postingState(posting.status) }}</span>
          <slot name="status" />
          <span v-if="posting.ownerNickname" class="muted">{{ displayName(posting.ownerNickname) }}</span>
        </div>
        <component :is="heading">{{ displayText(posting.title) }}</component>
      </div>
      <div v-if="$slots.action || $slots.report" class="posting-action"><slot name="report" /><slot name="action" /></div>
    </header>

    <dl class="posting-facts">
      <div><dt>예산</dt><dd>{{ budget }}</dd></div>
      <div v-if="posting.status === 'OPEN'">
        <dt>모집 마감</dt><dd><time :datetime="posting.recruitDeadline">{{ deadline }}</time></dd>
      </div>
      <div>
        <dt>희망 완료일</dt>
        <dd><time v-if="posting.desiredCompletionDate" :datetime="posting.desiredCompletionDate">{{ posting.desiredCompletionDate }}</time><span v-else>협의</span><small v-if="daysUntil(posting.desiredCompletionDate) !== null"> · {{ daysUntil(posting.desiredCompletionDate)! > 0 ? 'D-' + daysUntil(posting.desiredCompletionDate) : daysUntil(posting.desiredCompletionDate) === 0 ? 'D-Day' : '기한 지남' }}</small></dd>
      </div>
    </dl>
    <div v-if="posting.brief" class="info-block"><h2>의뢰 내용</h2><p class="preserve">{{ posting.brief }}</p></div>
    <section v-if="posting.items.length" class="posting-requirements" aria-labelledby="posting-requirements-title">
      <h2 id="posting-requirements-title">요구사항 <span class="badge">{{ posting.items.length }}개</span></h2>
      <ul class="requirements-grid">
        <li v-for="item in posting.items" :key="item.itemId">
          <div class="requirement-heading">
            <h3>{{ displayText(item.title) }}</h3>
            <span v-if="labels[item.state]" class="badge" :data-state="item.state">{{ labels[item.state] }}</span>
          </div>
          <p v-if="item.text" class="preserve">{{ item.text }}</p>
        </li>
      </ul>
    </section>
  </article>
</template>

<style scoped>
.posting-overview { display: grid; gap: 20px; margin: 0 0 12px; }
.posting-heading, .posting-byline, .requirement-heading { display: flex; align-items: center; justify-content: space-between; gap: 12px; }
.posting-heading { align-items: center; flex-wrap: wrap; gap:16px; }
.posting-heading > div:first-child { flex:1 1 360px; min-width:0; overflow-wrap:anywhere; }
.posting-heading :is(h1,h2) { margin:0; line-height:1.35; word-break:keep-all; text-wrap:balance; }
.posting-heading .badge, .posting-byline :deep(.application-marker) { font-size:13px; border-radius:7px; padding:5px 9px; }
.posting-byline { justify-content: start; flex-wrap: wrap; gap: 8px; margin-bottom: 8px; }
.posting-action { display:flex; align-items:center; flex-wrap:wrap; gap:12px; margin-left:auto; }
.posting-action:empty { display:none; }
.posting-action :deep(.primary) { display:inline-flex; justify-content:center; align-items:center; gap:7px; min-height:42px; }
.posting-facts {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(140px, 1fr));
  gap: 8px;
  margin: 0;
}
.posting-facts > div { display: grid; gap: 4px; align-content: start; padding: 12px 14px; border-radius: 10px; background: var(--soft); }
.posting-facts dt { color: var(--muted); font-size: 13px; }
.posting-facts dd { margin: 0; font-weight: 700; }
.posting-requirements { display: grid; gap: 10px; }
.requirements-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 245px), 1fr));
  gap: 10px;
  margin: 0;
  padding: 0;
  list-style: none;
}
.requirements-grid li { display: grid; align-content: start; gap: 7px; padding: 14px; border: 1px solid var(--border); border-radius: 10px; }
.requirement-heading { align-items: flex-start; }
.requirement-heading h3 { font-size: 15px; line-height: 1.45; }
.requirement-heading .badge { flex: none; }
.requirements-grid p { color: var(--muted); font-size: 14px; line-height: 1.55; }
@media (max-width: 540px) {
  .posting-action { width:100%; justify-content:space-between; }
  .posting-action :deep(.primary) { flex:1; }
  .posting-facts { grid-template-columns: 1fr; }
  .posting-facts > div { grid-template-columns: 6em minmax(0, 1fr); gap: 8px; align-items: baseline; }
  .posting-overview { gap: 16px; }
}
.info-block h2 { font-size:18px; margin-bottom:10px; }
.info-block p { margin:0; line-height:1.7; }
.posting-overview .requirements-grid { display:grid; grid-template-columns:repeat(auto-fit,minmax(min(240px,100%),1fr)); gap:14px; }
</style>

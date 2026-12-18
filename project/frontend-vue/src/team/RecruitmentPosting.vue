<script setup lang="ts">
import type { Posting } from './recruitment'
import { commercialTerm, requirementLabel } from './consultation-items'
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
        <p class="posting-byline">
          <span class="badge" :class="{ 'status-open': posting.status === 'OPEN' }" :data-state="posting.status">{{ postingState(posting.status) }}</span>
          <slot name="status" />
          <span v-if="posting.ownerNickname" class="muted">{{ posting.ownerNickname }}</span>
        </p>
        <component :is="heading">{{ posting.title }}</component>
      </div>
      <div v-if="$slots.action" class="posting-action"><slot name="action" /></div>
    </header>

    <dl class="posting-facts">
      <div><dt>예산</dt><dd>{{ budget }}</dd></div>
      <div v-if="posting.status === 'OPEN'">
        <dt>모집 마감</dt><dd><time :datetime="posting.recruitDeadline">{{ deadline }}</time></dd>
      </div>
      <div>
        <dt>희망 완료일</dt>
        <dd><time v-if="posting.desiredCompletionDate" :datetime="posting.desiredCompletionDate">{{ posting.desiredCompletionDate }}</time><span v-else>협의</span></dd>
      </div>
    </dl>
    <p v-if="posting.brief" class="preserve">{{ posting.brief }}</p>
    <section v-if="posting.items.length" class="posting-requirements" aria-labelledby="posting-requirements-title">
      <h2 id="posting-requirements-title">요구사항</h2>
      <ul class="requirements-grid">
        <li v-for="item in posting.items" :key="item.itemId">
          <small v-if="item.state === 'EXCLUDED'">제외 조건</small>
          <small v-else-if="item.title !== requirementLabel(item.itemKey, item.kind)">{{ requirementLabel(item.itemKey, item.kind) }}</small>
          <div class="requirement-heading">
            <h3>{{ item.title }}</h3>
            <span v-if="labels[item.state]" class="badge" :data-state="item.state" :class="{ 'status-discuss': item.state === 'UNDECIDED' }">{{ item.state === 'KNOWN' && commercialTerm(item.itemKey) ? '희망 조건' : labels[item.state] }}</span>
          </div>
          <p v-if="item.text && item.text !== item.title" class="preserve">{{ item.text }}</p>
        </li>
      </ul>
    </section>
  </article>
</template>

<style scoped>
.posting-overview { display: grid; gap: 20px; margin: 0 0 12px; }
.posting-heading, .posting-byline, .requirement-heading { display: flex; align-items: center; justify-content: space-between; gap: 12px; }
.posting-heading { align-items: flex-end; flex-wrap: wrap; }
.posting-heading > div:first-child { min-width: 0; }
.posting-byline { justify-content: start; flex-wrap: wrap; gap: 8px; margin-bottom: 8px; }
.posting-action { max-width: 100%; display: flex; align-items: center; flex-wrap: wrap; gap: 12px; }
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
.requirements-grid small { color: var(--blue-dark); font-weight: 650; }
.requirement-heading { align-items: flex-start; flex-wrap: wrap; gap: 8px; }
.requirement-heading h3 { font-size: 15px; line-height: 1.45; }
.requirement-heading .badge { flex: none; }
.requirements-grid p { color: var(--muted); font-size: 14px; line-height: 1.55; }
@media (max-width: 540px) {
  .posting-facts { grid-template-columns: 1fr; }
  .posting-facts > div { grid-template-columns: 6em minmax(0, 1fr); gap: 8px; align-items: baseline; }
  .posting-overview { gap: 16px; }
}
</style>

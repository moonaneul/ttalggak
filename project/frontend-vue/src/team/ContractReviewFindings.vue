<script setup lang="ts">
import HelpTip from './HelpTip.vue'
import { computed, ref } from 'vue'
import { termInputs } from './contract-format'
import { combine, type EditBase, type Finding, type ReviewChange } from './contract-review-edits'
import type { Guard } from './contract-intelligence-view'
const props = defineProps<{ findings:Finding[]; base?:EditBase; guard:Guard; locked:boolean }>()
const emit = defineEmits<{ apply:[value:ReviewChange] }>()
const extra=computed(()=>props.findings.filter(f=>f.context))
const primary=computed(()=>props.findings.filter(f=>f.priority && !f.context))
const secondary=computed(()=>props.findings.filter(f=>!f.priority))
const selected=ref<Finding['topic']>()
const current=computed(()=>primary.value.find(f=>f.topic===selected.value) ?? primary.value[0])
const selectedLabels=computed(()=>props.findings.filter(f=>f.edit?.selected).map(f=>f.label))
const groups=computed(()=>[
  { main:true, items:primary.value, extra:false },
  { main:false, items:extra.value, extra:true },
  { main:false, items:secondary.value },
].filter(g=>g.items.length))
const edits = computed(()=>props.findings.flatMap(f=>f.edit ? [f.edit] : []))
const count = computed(()=>edits.value.filter(e=>e.selected).length)
const plan = computed(()=>props.base ? combine(props.base.original,edits.value) : null)
const changed = computed(()=>termInputs.filter(t=>plan.value?.changes[t.key]))
function apply() {
  if (props.locked || !props.base || !count.value || !plan.value || plan.value.error) return
  emit('apply',{guard:props.guard,base:props.base,changes:plan.value.changes})
}
</script>
<template>
  <div v-if="findings.length" class="findings">
    <section v-for="group in groups" :key="group.extra ? 'extra' : String(group.main)">
      <template v-if="group.main">
      <h3>확인할 질문 <span>{{ primary.length }}개</span></h3>
      <nav class="choose" aria-label="확인할 질문">
        <button type="button" v-for="x in primary" :key="x.topic" @click="selected=x.topic" :aria-pressed="current?.topic===x.topic">{{ x.label }}{{ x.edit?.selected?' ✓':'' }}</button>
      </nav>
      </template>
      <template v-if="group.extra">
        <h3>작업을 보고 제안하는 추가 조건 <span>{{ extra.length }}개</span></h3>
        <p>법적 의무가 아닌 작성 예시예요. 필요한 문구만 선택해 수정할 수 있어요.</p>
      </template>
      <component :is="group.main || group.extra ? 'div' : 'details'" :open="!group.main && !primary.length ? true : undefined" :class="{other: !group.main}">
      <summary v-if="!group.main && !group.extra">계약 문구만 확인한 항목 {{ secondary.length }}개</summary>
      <article v-for="f in group.items" v-show="!group.main || current?.topic===f.topic" :key="f.topic">
        <strong v-if="!group.main">{{ f.label }}</strong>
        <h4>{{ f.question }}</h4>
        <p v-if="f.context">{{ f.context }}</p>
        <blockquote v-if="group.main && f.original"><b>계약 원문</b>{{ f.original }}</blockquote>
        <details v-if="f.cite" class="law">
          <summary>참고 조문 · {{ f.cite.law.law_name }} 제{{ f.cite.law.article_no }}조{{ f.cite.law.article_branch ? '의'+f.cite.law.article_branch : '' }}{{ f.cite.label }}</summary>
          <p>{{ f.reason }}</p>
          <p>시행일 {{ f.cite.law.effective_on }}</p>
          <p>{{ f.cite.text }}</p>
          <p v-if="f.cross">민법 제665조 제2항 · {{ f.cross.text }}</p>
          <p v-else-if="f.cross===null">함께 확인할 조문을 찾지 못했어요.</p>
          <a :href="f.cite.law.source_url" target="_blank" rel="noopener noreferrer">공식 원문 ↗</a> · 적용 여부는 별도 확인이 필요해요.
        </details>
        <template v-if="base && f.edit">
          <label class="choice">
            <input type="checkbox" v-model="f.edit.selected" :aria-label="f.label+' 수정안 선택'">
            <span><b>수정안 선택</b><span v-if="!f.edit.selected">{{ f.edit.addition }}</span></span>
          </label>
          <div v-if="f.edit.selected" class="edit">
            <label>반영할 조건
              <select v-model="f.edit.field">
                <option value="">조건 선택</option>
                <option v-for="t in termInputs" :value="t.key" :key="t.key">{{ t.label }}</option>
              </select>
            </label>
            <label>추가할 문구<textarea v-model="f.edit.addition" rows="2" maxlength="2000"/></label>
          </div>
        </template>
      </article>
      </component>
    </section>
    <section v-if="base && count && plan" class="compare">
      <h3>반영 전후 비교 <HelpTip label="선택한 항목">{{ selectedLabels.join(' · ') }}</HelpTip></h3>
      <div v-for="item in changed" :key="item.key">
        <strong>{{ item.label }}</strong>
        <div class="pair">
          <div><small>현재</small>{{ base.original[item.key] }}</div>
          <div><small>수정 후</small>{{ base.original[item.key] }}<mark>{{ plan.changes[item.key]?.slice(base.original[item.key].length) }}</mark></div>
        </div>
      </div>
      <p v-if="plan.error" role="alert">{{ plan.error }}</p>
      <p v-else>반영 후 편집창에서 저장해 주세요.</p>
      <button class="button primary" type="button" :disabled="locked || !!plan.error" @click="apply">선택한 수정안 {{ count }}개 반영</button>
    </section>
  </div>
</template>
<style scoped>
.findings { display:flex; flex-direction:column; line-height:1.6; overflow-wrap:anywhere; color:var(--ink); }
.findings section { min-width:0; }
.findings h3 { display:flex; align-items:center; gap:7px; margin:22px 0 6px; font-size:1.09rem; letter-spacing:-.025em; }
.findings h3 span { color:var(--muted); font-size:.9rem; font-weight:550; }
.choose { display:flex; flex-wrap:wrap; gap:0 20px; border-bottom:1px solid var(--border); }
.team-app .choose button { padding:10px 2px; margin-bottom:-1px; color:var(--muted); border:0; border-radius:0; border-bottom:2px solid transparent; background:transparent; }
.team-app .choose button:is([aria-pressed=true],:hover) { color:var(--ink); border-bottom-color:var(--ink); background:transparent; }
.findings :is(summary,button):focus-visible,.choice:focus-within { outline:2px solid var(--ink); outline-offset:3px; }
article { padding:20px 0; }
article > strong { font-size:.9rem; color:var(--muted); }
.findings h4 { font-size:1.08rem; line-height:1.58; letter-spacing:-.02em; margin:0; word-break:keep-all; text-wrap:pretty; max-width:70ch; }
blockquote { padding:0 12px; margin:14px 0 8px; white-space:pre-line; color:var(--muted); border-left:2px solid var(--line); font-size:.925rem; }
blockquote b,.choice b,.pair small { display:block; font-size:.84rem; margin-bottom:3px; font-weight:650; }
summary { cursor:pointer; font-weight:600; }
.law,.other > summary { font-size:.89rem; color:var(--muted); }
.law summary { width:fit-content; padding:5px 0; }
.law p { white-space:pre-wrap; }
.choice { display:flex; align-items:flex-start; gap:11px; margin-top:15px; padding:14px 16px; border:1px solid var(--border); background:var(--soft); border-radius:10px; font-size:.95rem; font-weight:500; cursor:pointer; }
.choice b { font-size:.93rem; }
.choice:has(:checked),.choice:hover { background:white; border-color:var(--ink); }
.choice:has(:checked) b { margin:0; }
.choice input { flex:none; width:18px; height:18px; margin:3px 0 0; accent-color:var(--primary); }
.edit,.compare { display:grid; gap:14px; min-width:0; }
.edit { grid-template-columns:minmax(155px,1fr) 2fr; margin-top:16px; }
.edit label { min-width:0; display:block; font-size:.89rem; }
.edit select,.edit textarea { display:block; margin-top:5px; width:100%; }
.edit textarea { min-height:90px; }
.other { border-top:1px solid var(--border); }
.other > summary { padding:15px 0; }
.other article+article { border-top:1px solid var(--border); }
.compare { border-top:1px solid var(--border); padding-bottom:20px; grid-template-columns:minmax(0,1fr); }
.compare h3 { margin-bottom:0; }
.compare p { margin:0; color:var(--muted); font-size:.91rem; }
.compare [role=alert] { color:var(--red-text); }
.pair { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:10px; margin-top:8px; }
.pair div { padding:14px; font-size:.94rem; white-space:pre-wrap; border-radius:8px; background:var(--soft); }
.pair small { color:var(--muted); }
.pair mark { color:var(--green-text); background:var(--green-soft); font-weight:650; }
@media (max-width:680px) {
  .edit,.pair { grid-template-columns:minmax(0,1fr); }
  .findings h4 { font-size:1rem; }
  .choose { column-gap:14px; }
  .choice { padding:12px; }
}
</style>
